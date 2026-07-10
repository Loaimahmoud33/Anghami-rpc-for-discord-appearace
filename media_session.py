"""
Anghami Discord RPC — Windows Media Session Wrapper
Uses the Windows.Media.Control API (via winsdk) to detect Anghami playback.
Falls back to reading the Anghami window title if the media session isn't found.
"""

import asyncio
import ctypes
import ctypes.wintypes
import logging
from dataclasses import dataclass, field
from typing import Optional, List

from winsdk.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as MediaManager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
)

logger = logging.getLogger("anghami_rpc.media")


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------
@dataclass
class MediaInfo:
    """Represents the currently playing track."""
    title: str = ""
    artist: str = ""
    album: str = ""
    is_playing: bool = False
    source_id: str = ""

    @property
    def is_valid(self) -> bool:
        """True if we have at least a title."""
        return bool(self.title.strip())

    def __eq__(self, other):
        if not isinstance(other, MediaInfo):
            return False
        return (self.title == other.title
                and self.artist == other.artist
                and self.is_playing == other.is_playing)

    def __repr__(self):
        status = ">" if self.is_playing else "||"
        return f"{status} {self.title} - {self.artist} [{self.album}]"


# ---------------------------------------------------------------------------
# Windows Media Session (primary method)
# ---------------------------------------------------------------------------
async def _get_all_sessions():
    """Get all active media sessions from Windows."""
    try:
        manager = await MediaManager.request_async()
        return manager.get_sessions()
    except Exception as e:
        logger.error(f"Failed to get media sessions: {e}")
        return []


async def _get_session_info(session) -> MediaInfo:
    """Extract media info from a single session."""
    try:
        info = await session.try_get_media_properties_async()
        playback = session.get_playback_info()

        is_playing = (playback.playback_status == PlaybackStatus.PLAYING)

        return MediaInfo(
            title=info.title or "",
            artist=info.artist or "",
            album=info.album_title or "",
            is_playing=is_playing,
            source_id=session.source_app_user_model_id or "",
        )
    except Exception as e:
        logger.debug(f"Failed to read session info: {e}")
        return MediaInfo()


async def find_anghami_session(keywords: List[str]) -> Optional[MediaInfo]:
    """
    Search all media sessions for one that matches Anghami.
    
    Args:
        keywords: list of substrings to match in the source_app_user_model_id
                  (case-insensitive). e.g. ["anghami"]
    
    Returns:
        MediaInfo if found, None otherwise.
    """
    sessions = await _get_all_sessions()

    for session in sessions:
        source_id = (session.source_app_user_model_id or "").lower()
        for kw in keywords:
            if kw.lower() in source_id:
                info = await _get_session_info(session)
                if info.is_valid:
                    logger.debug(f"Found Anghami session: {source_id} → {info}")
                    return info

    return None


async def list_all_sessions() -> List[dict]:
    """
    Debug helper: list all active media sessions with their IDs and track info.
    Useful for finding Anghami's exact source_app_user_model_id.
    """
    sessions = await _get_all_sessions()
    results = []

    for session in sessions:
        info = await _get_session_info(session)
        results.append({
            "source_id": session.source_app_user_model_id or "(unknown)",
            "title": info.title,
            "artist": info.artist,
            "album": info.album,
            "is_playing": info.is_playing,
        })

    return results


# ---------------------------------------------------------------------------
# Window title fallback
# ---------------------------------------------------------------------------

# Characters Anghami uses as play/pause indicators in window titles
_PLAY_INDICATORS = ["\u25b6", "\u25ba", "\u23f5", "\u25b7"]  # various play triangles
_PAUSE_INDICATORS = ["\u23f8", "\u275a\u275a", "||", "\u2016"]  # various pause symbols


def _find_anghami_window_title() -> Optional[str]:
    """
    Scan all visible windows for the Anghami desktop app and return its title.
    
    Identifies Anghami by its process executable name (Anghami.exe) since the
    window title only shows track info when playing (e.g. "▶ Another Love - Tom Odell")
    without the word "Anghami" in it.
    """
    import os

    EnumWindows = ctypes.windll.user32.EnumWindows
    GetWindowTextW = ctypes.windll.user32.GetWindowTextW
    GetWindowTextLengthW = ctypes.windll.user32.GetWindowTextLengthW
    IsWindowVisible = ctypes.windll.user32.IsWindowVisible
    GetWindowThreadProcessId = ctypes.windll.user32.GetWindowThreadProcessId
    OpenProcess = ctypes.windll.kernel32.OpenProcess
    CloseHandle = ctypes.windll.kernel32.CloseHandle
    GetModuleFileNameExW = ctypes.windll.psapi.GetModuleFileNameExW

    PROCESS_QUERY_INFORMATION = 0x0400
    PROCESS_VM_READ = 0x0010

    WNDENUMPROC = ctypes.WINFUNCTYPE(
        ctypes.wintypes.BOOL,
        ctypes.wintypes.HWND,
        ctypes.wintypes.LPARAM,
    )

    result = [None]

    def callback(hwnd, _lparam):
        if not IsWindowVisible(hwnd):
            return True

        length = GetWindowTextLengthW(hwnd)
        if length == 0:
            return True

        buf = ctypes.create_unicode_buffer(length + 1)
        GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value
        title_lower = title.lower()

        # Quick check: if "anghami" is in the title, it's definitely ours
        is_anghami = "anghami" in title_lower

        # If not obvious from title, check the process executable name
        if not is_anghami:
            pid = ctypes.wintypes.DWORD()
            GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            hProcess = OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid.value)
            if hProcess:
                try:
                    exe_buf = ctypes.create_unicode_buffer(512)
                    GetModuleFileNameExW(hProcess, None, exe_buf, 512)
                    exe_name = os.path.basename(exe_buf.value).lower()
                    is_anghami = "anghami" in exe_name
                finally:
                    CloseHandle(hProcess)

        if is_anghami:
            # Check if the title contains track info (separator or play indicator)
            has_track_separator = (" - " in title or " \u2014 " in title)
            has_play_indicator = any(title.lstrip().startswith(c) for c in _PLAY_INDICATORS + _PAUSE_INDICATORS)

            if has_track_separator or has_play_indicator:
                result[0] = title
                return False  # Stop enumeration

        return True

    EnumWindows(WNDENUMPROC(callback), 0)
    return result[0]


def _parse_window_title(raw_title: str) -> Optional[MediaInfo]:
    """
    Parse Anghami's window title into MediaInfo.
    
    Handles formats like:
      "▶ Another Love - Tom Odell"
      "▶ Song - Artist | Play on Anghami"
      "Song - Artist"
    """
    title = raw_title.strip()

    # Detect play/pause state from prefix
    is_playing = True
    for indicator in _PAUSE_INDICATORS:
        if title.startswith(indicator):
            is_playing = False
            title = title[len(indicator):].lstrip()
            break
    else:
        for indicator in _PLAY_INDICATORS:
            if title.startswith(indicator):
                is_playing = True
                title = title[len(indicator):].lstrip()
                break

    # Remove trailing suffixes like "| Play on Anghami"
    for suffix_sep in [" | Play on Anghami", " | Anghami", " - Anghami"]:
        if title.lower().endswith(suffix_sep.lower()):
            title = title[:len(title) - len(suffix_sep)].rstrip()
            break

    # Split into song - artist
    for sep in [" \u2014 ", " - "]:
        if sep in title:
            parts = title.split(sep, 1)
            song = parts[0].strip()
            artist = parts[1].strip()
            if song:
                return MediaInfo(
                    title=song,
                    artist=artist,
                    album="",
                    is_playing=is_playing,
                    source_id="window_title",
                )

    return None


def get_media_from_window_title() -> Optional[MediaInfo]:
    """
    Fallback method: parse Anghami's window title to extract track info.
    """
    raw_title = _find_anghami_window_title()
    if not raw_title:
        return None
    return _parse_window_title(raw_title)



# ---------------------------------------------------------------------------
# Unified getter
# ---------------------------------------------------------------------------
def get_anghami_media(keywords: List[str]) -> Optional[MediaInfo]:
    """
    Get currently playing Anghami track info.
    Tries the window title method first (fast, reliable for Anghami desktop),
    then falls back to the Windows Media Session API.
    """
    # Primary: window title (fast, no async overhead)
    # The Anghami desktop app doesn't register with Windows Media Sessions,
    # so this is actually the more reliable method.
    info = get_media_from_window_title()
    if info and info.is_valid:
        return info

    # Fallback: Windows Media Session API (for future-proofing)
    try:
        loop = asyncio.new_event_loop()
        info = loop.run_until_complete(find_anghami_session(keywords))
        loop.close()
        if info and info.is_valid:
            return info
    except Exception as e:
        logger.debug(f"Media session API failed: {e}")

    return None
