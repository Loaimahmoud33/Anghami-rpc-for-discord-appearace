"""
Anghami Discord RPC — Core Loop
Polls for Anghami media info and updates Discord presence.
Runs in a background thread controlled by the tray app.
"""

import logging
import threading
import time
from typing import Optional

from config import logger as root_logger
from media_session import MediaInfo, get_anghami_media
from discord_presence import DiscordPresence

logger = logging.getLogger("anghami_rpc.core")


class AnghamiRPC:
    """
    Core controller that ties media detection to Discord presence.
    Designed to run in a background thread.
    """

    def __init__(self, client_id: str, poll_interval: float = 5.0,
                 anghami_keywords: list = None, large_image_key: str = "anghami_logo",
                 large_image_text: str = "Anghami"):
        self.poll_interval = poll_interval
        self.anghami_keywords = anghami_keywords or ["anghami"]

        self._discord = DiscordPresence(
            client_id=client_id,
            large_image_key=large_image_key,
            large_image_text=large_image_text,
        )

        self._running = False
        self._paused = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._last_media: Optional[MediaInfo] = None
        self._current_status = "Idle"

        # Reconnect tracking
        self._reconnect_attempts = 0
        self._max_reconnect_delay = 60  # seconds

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def status(self) -> str:
        """Human-readable current status."""
        return self._current_status

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def current_track(self) -> Optional[MediaInfo]:
        return self._last_media

    def start(self):
        """Start the RPC loop in a background thread."""
        if self._running:
            logger.warning("RPC loop already running")
            return

        self._stop_event.clear()
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True, name="anghami-rpc")
        self._thread.start()
        logger.info("Anghami RPC started")

    def stop(self):
        """Stop the RPC loop and disconnect from Discord."""
        self._running = False
        self._stop_event.set()
        self._discord.clear_presence()
        self._discord.disconnect()
        self._current_status = "Stopped"
        self._last_media = None

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=10)

        logger.info("Anghami RPC stopped")

    def pause(self):
        """Pause presence updates (keep connection alive)."""
        self._paused = True
        self._discord.clear_presence()
        self._current_status = "Paused"
        logger.info("RPC paused")

    def resume(self):
        """Resume presence updates."""
        self._paused = False
        self._last_media = None  # Force an update on resume
        self._current_status = "Resuming..."
        logger.info("RPC resumed")

    # ------------------------------------------------------------------
    # Core loop
    # ------------------------------------------------------------------

    def _loop(self):
        """Main polling loop — runs in a background thread."""
        self._current_status = "Connecting to Discord..."

        # Initial connection
        if not self._discord.connect():
            self._current_status = "Waiting for Discord..."
            self._wait_for_discord()

        self._current_status = "Watching for Anghami..."
        self._reconnect_attempts = 0

        while not self._stop_event.is_set():
            try:
                if self._paused:
                    self._stop_event.wait(self.poll_interval)
                    continue

                self._poll_and_update()

            except Exception as e:
                logger.error(f"Error in RPC loop: {e}", exc_info=True)
                self._current_status = f"Error: {e}"

            self._stop_event.wait(self.poll_interval)

    def _poll_and_update(self):
        """Single poll cycle: check media and update Discord if needed."""
        media = get_anghami_media(self.anghami_keywords)

        if media and media.is_valid and media.is_playing:
            # Track is playing
            if media != self._last_media:
                # Track changed — reset the listen timer
                self._discord._listen_start_time = None
                success = self._discord.update_presence(
                    title=media.title,
                    artist=media.artist,
                    album=media.album,
                )
                if success:
                    self._last_media = media
                    self._current_status = f"Now Playing: {media.title} - {media.artist}"
                    self._reconnect_attempts = 0
                elif not self._discord.connected:
                    self._handle_discord_disconnect()

        elif self._last_media is not None:
            # Nothing playing anymore — clear presence
            self._discord.clear_presence()
            self._last_media = None
            self._current_status = "Anghami paused / not playing"

    def _wait_for_discord(self):
        """Wait for Discord to become available (e.g., user hasn't opened it yet)."""
        while not self._stop_event.is_set():
            if self._discord.connect():
                return
            delay = min(10 * (self._reconnect_attempts + 1), self._max_reconnect_delay)
            self._reconnect_attempts += 1
            self._current_status = f"Waiting for Discord... (retry in {delay}s)"
            self._stop_event.wait(delay)

    def _handle_discord_disconnect(self):
        """Handle a Discord disconnection with exponential backoff."""
        self._current_status = "Discord disconnected, reconnecting..."
        delay = min(5 * (self._reconnect_attempts + 1), self._max_reconnect_delay)
        self._reconnect_attempts += 1
        logger.warning(f"Discord disconnected. Retrying in {delay}s...")
        self._stop_event.wait(delay)
        self._discord.reconnect()
