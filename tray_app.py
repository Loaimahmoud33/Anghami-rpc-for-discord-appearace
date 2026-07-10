"""
Anghami Discord RPC — System Tray Application
Provides a clean tray icon with controls for the RPC loop.
"""

import logging
import threading
from io import BytesIO

import pystray
from PIL import Image, ImageDraw, ImageFont

from anghami_rpc import AnghamiRPC

logger = logging.getLogger("anghami_rpc.tray")


def _create_tray_icon() -> Image.Image:
    """
    Generate a simple but recognizable tray icon.
    A purple circle with a white music note — matches Anghami's brand vibe.
    """
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Purple gradient-ish circle (Anghami's brand color)
    draw.ellipse([2, 2, size - 3, size - 3], fill=(138, 43, 226), outline=(100, 20, 180), width=2)

    # White music note (♫) — draw manually for crispness
    # Note stem
    draw.rectangle([38, 12, 41, 42], fill="white")
    # Note head (ellipse)
    draw.ellipse([26, 38, 42, 50], fill="white")
    # Flag
    draw.rectangle([38, 12, 50, 15], fill="white")
    draw.rectangle([47, 12, 50, 30], fill="white")
    draw.ellipse([35, 26, 50, 38], fill="white")

    return img


class TrayApp:
    """System tray application for controlling the Anghami RPC."""

    def __init__(self, rpc: AnghamiRPC):
        self.rpc = rpc
        self._icon: pystray.Icon = None
        self._status_item = None

    def _get_status_text(self) -> str:
        """Get the current status for display."""
        return self.rpc.status

    def _build_menu(self) -> pystray.Menu:
        """Build the right-click context menu."""
        return pystray.Menu(
            pystray.MenuItem(
                lambda item: f"  {self._get_status_text()}",
                action=None,
                enabled=False,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                lambda item: "> Resume" if self.rpc.is_paused else "|| Pause",
                self._on_toggle_pause,
            ),
            pystray.MenuItem(
                "Show All Media Sessions",
                self._on_debug_sessions,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Quit",
                self._on_quit,
            ),
        )

    def _on_toggle_pause(self, icon, item):
        """Toggle pause/resume."""
        if self.rpc.is_paused:
            self.rpc.resume()
        else:
            self.rpc.pause()
        self._update_tooltip()

    def _on_debug_sessions(self, icon, item):
        """Print all active media sessions to the console for debugging."""
        import asyncio
        from media_session import list_all_sessions

        async def _list():
            sessions = await list_all_sessions()
            print("\n" + "=" * 60)
            print("  Active Media Sessions")
            print("=" * 60)
            if not sessions:
                print("  (no active sessions found)")
            for i, s in enumerate(sessions, 1):
                status = "Playing" if s["is_playing"] else "Paused"
                print(f"\n  [{i}] Source ID: {s['source_id']}")
                print(f"      Title:  {s['title']}")
                print(f"      Artist: {s['artist']}")
                print(f"      Album:  {s['album']}")
                print(f"      Status: {status}")
            print("=" * 60 + "\n")

        try:
            loop = asyncio.new_event_loop()
            loop.run_until_complete(_list())
            loop.close()
        except Exception as e:
            print(f"Error listing sessions: {e}")

    def _on_quit(self, icon, item):
        """Shut down everything."""
        logger.info("Quit requested from tray")
        self.rpc.stop()
        icon.stop()

    def _update_tooltip(self):
        """Update the tray icon tooltip."""
        if self._icon:
            self._icon.title = f"Anghami RPC - {self._get_status_text()}"

    def _tooltip_updater(self):
        """Background thread to periodically update the tooltip."""
        import time
        while self.rpc.is_running:
            self._update_tooltip()
            time.sleep(3)

    def run(self):
        """
        Start the tray application. This blocks the main thread.
        The RPC loop should already be started before calling this.
        """
        icon_image = _create_tray_icon()

        self._icon = pystray.Icon(
            name="AnghamiRPC",
            icon=icon_image,
            title=f"Anghami RPC - {self._get_status_text()}",
            menu=self._build_menu(),
        )

        # Start tooltip updater in background
        tooltip_thread = threading.Thread(
            target=self._tooltip_updater, daemon=True, name="tooltip-updater"
        )
        tooltip_thread.start()

        logger.info("Tray app started")
        self._icon.run()
