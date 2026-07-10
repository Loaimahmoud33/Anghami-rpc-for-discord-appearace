"""
Anghami Discord RPC — Discord Rich Presence Wrapper
Manages the connection to Discord and updates the activity status.
"""

import logging
import time
from typing import Optional

from pypresence import Presence, exceptions as rpc_exceptions
from pypresence.types import ActivityType

logger = logging.getLogger("anghami_rpc.discord")


class DiscordPresence:
    """Wraps pypresence for clean connect/disconnect/update lifecycle."""

    def __init__(self, client_id: str, large_image_key: str = "anghami_logo",
                 large_image_text: str = "Anghami"):
        self.client_id = client_id
        self.large_image_key = large_image_key
        self.large_image_text = large_image_text

        self._rpc: Optional[Presence] = None
        self._connected = False
        self._last_update_time = 0.0
        self._listen_start_time: Optional[int] = None

    @property
    def connected(self) -> bool:
        return self._connected

    def connect(self) -> bool:
        """
        Connect to Discord IPC. Returns True if successful.
        Safe to call even if already connected.
        """
        if self._connected:
            return True

        try:
            self._rpc = Presence(self.client_id)
            self._rpc.connect()
            self._connected = True
            logger.info("Connected to Discord RPC")
            return True
        except Exception as e:
            logger.warning(f"Could not connect to Discord: {e}")
            self._connected = False
            return False

    def disconnect(self):
        """Disconnect from Discord IPC."""
        if self._rpc and self._connected:
            try:
                self._rpc.clear()
                self._rpc.close()
                logger.info("Disconnected from Discord RPC")
            except Exception:
                pass
        self._connected = False
        self._rpc = None
        self._listen_start_time = None

    def update_presence(self, title: str, artist: str, album: str = "") -> bool:
        """
        Update Discord status to show the current track.
        Respects the 15-second rate limit.
        
        Returns True if the update was sent.
        """
        if not self._connected:
            if not self.connect():
                return False

        now = time.time()
        if now - self._last_update_time < 14:  # slight buffer under 15s
            return False

        # Set start timestamp for elapsed time display
        if self._listen_start_time is None:
            self._listen_start_time = int(time.time())

        try:
            kwargs = {
                "activity_type": ActivityType.LISTENING,
                "details": title[:128] if title else "Unknown Track",
                "state": f"by {artist[:128]}" if artist else "Unknown Artist",
                "large_image": self.large_image_key,
                "large_text": album[:128] if album else self.large_image_text,
                "start": self._listen_start_time,
            }

            self._rpc.update(**kwargs)
            self._last_update_time = now
            logger.info(f"Discord updated: {title} -- {artist}")
            return True

        except (rpc_exceptions.InvalidID, BrokenPipeError, OSError) as e:
            logger.warning(f"Discord connection lost: {e}")
            self._connected = False
            self._listen_start_time = None
            return False
        except Exception as e:
            logger.error(f"Failed to update Discord: {e}")
            return False

    def clear_presence(self) -> bool:
        """Clear the Discord activity status."""
        if not self._connected or not self._rpc:
            return False

        try:
            self._rpc.clear()
            self._listen_start_time = None
            logger.info("Discord presence cleared")
            return True
        except Exception as e:
            logger.debug(f"Failed to clear presence: {e}")
            return False

    def reconnect(self) -> bool:
        """Force a reconnection cycle."""
        self.disconnect()
        time.sleep(1)
        return self.connect()
