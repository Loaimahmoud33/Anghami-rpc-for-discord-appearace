"""
Anghami Discord RPC — Entry Point
Launches the RPC loop and system tray application.

Usage:
    python main.py              Start normally (tray app)
    python main.py --debug      Show all active media sessions and exit
    python main.py --console    Run without tray app (console only)
"""

import argparse
import asyncio
import os
import signal
import sys
import time

# Force UTF-8 output on Windows console (handles Arabic song titles etc.)
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from config import load_config, get_client_id, logger
from anghami_rpc import AnghamiRPC
from tray_app import TrayApp


def run_debug():
    """Debug mode: list all active media sessions and exit."""
    from media_session import list_all_sessions

    print("\n[*] Scanning for active media sessions...\n")

    async def _scan():
        sessions = await list_all_sessions()
        if not sessions:
            print("  [!] No active media sessions found.")
            print("  Make sure you have music playing in Anghami or another player.\n")
            return

        for i, s in enumerate(sessions, 1):
            status = "Playing" if s["is_playing"] else "Paused"
            print(f"  [{i}] Source ID: {s['source_id']}")
            print(f"      Title:  {s['title']}")
            print(f"      Artist: {s['artist']}")
            print(f"      Album:  {s['album']}")
            print(f"      Status: {status}")
            print()

        print("  [TIP] Copy the Source ID for Anghami and add it to your")
        print("        config if auto-detection isn't working.\n")

    loop = asyncio.new_event_loop()
    loop.run_until_complete(_scan())
    loop.close()


def run_console(rpc: AnghamiRPC):
    """Run in console-only mode (no tray icon)."""
    rpc.start()

    print("\n[>] Anghami Discord RPC is running (console mode)")
    print("    Press Ctrl+C to stop\n")

    def _signal_handler(sig, frame):
        print("\n\n[x] Shutting down...")
        rpc.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, _signal_handler)

    try:
        while rpc.is_running:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        rpc.stop()


def run_tray(rpc: AnghamiRPC):
    """Run with system tray icon (default mode)."""
    rpc.start()
    tray = TrayApp(rpc)
    try:
        tray.run()  # Blocks main thread
    except KeyboardInterrupt:
        pass
    finally:
        rpc.stop()


def main():
    parser = argparse.ArgumentParser(
        description="Anghami Discord RPC -- Show your Anghami music on Discord"
    )
    parser.add_argument(
        "--debug", action="store_true",
        help="List all active media sessions and exit (useful for finding Anghami's ID)"
    )
    parser.add_argument(
        "--console", action="store_true",
        help="Run in console mode without the system tray icon"
    )
    args = parser.parse_args()

    # Debug mode
    if args.debug:
        run_debug()
        return

    # Load config and get Client ID
    config = load_config()
    client_id = get_client_id(config)

    # Print banner
    print()
    print("  +--------------------------------------+")
    print("  |   Anghami Discord RPC                |")
    print("  +--------------------------------------+")
    print(f"  |  Client ID: ...{client_id[-6:]}                 |")
    print(f"  |  Poll interval: {config['poll_interval']}s                  |")
    print("  +--------------------------------------+")
    print()

    # Create the RPC controller
    rpc = AnghamiRPC(
        client_id=client_id,
        poll_interval=config["poll_interval"],
        anghami_keywords=config["anghami_keywords"],
        large_image_key=config.get("large_image_key", "anghami_logo"),
        large_image_text=config.get("large_image_text", "Anghami"),
    )

    if args.console:
        run_console(rpc)
    else:
        run_tray(rpc)


if __name__ == "__main__":
    main()
