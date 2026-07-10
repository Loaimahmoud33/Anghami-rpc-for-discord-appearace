"""
Anghami Discord RPC — Configuration
Stores settings and handles first-launch Client ID setup.
"""

import json
import os
import sys
import logging

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_CONFIG_DIR = os.path.join(os.getenv("APPDATA", ""), "AnghamiDiscordRPC")
_CONFIG_FILE = os.path.join(_CONFIG_DIR, "settings.json")

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DEFAULT_CONFIG = {
    "discord_client_id": "",
    "poll_interval": 5,          # seconds between media session checks
    "update_interval": 15,       # minimum seconds between Discord updates (rate limit)
    "anghami_keywords": [        # substrings to match in source_app_user_model_id
        "anghami",
    ],
    "show_album": True,
    "large_image_key": "anghami_logo",   # asset name uploaded in Discord Dev Portal
    "large_image_text": "Anghami",
}

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_LEVEL = logging.INFO

logging.basicConfig(format=LOG_FORMAT, level=LOG_LEVEL)
logger = logging.getLogger("anghami_rpc")


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------
def _ensure_config_dir():
    os.makedirs(_CONFIG_DIR, exist_ok=True)


def load_config() -> dict:
    """Load saved config from disk, or return defaults."""
    _ensure_config_dir()
    if os.path.exists(_CONFIG_FILE):
        try:
            with open(_CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            # Merge with defaults so new keys are always present
            merged = {**DEFAULT_CONFIG, **saved}
            return merged
        except (json.JSONDecodeError, OSError):
            pass
    return dict(DEFAULT_CONFIG)


def save_config(config: dict):
    """Persist config to disk."""
    _ensure_config_dir()
    with open(_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


def get_client_id(config: dict) -> str:
    """Return the Discord Client ID, prompting the user if not set."""
    client_id = config.get("discord_client_id", "").strip()
    if client_id:
        return client_id

    # First-launch prompt
    print("\n" + "=" * 60)
    print("  Anghami Discord RPC -- First-Time Setup")
    print("=" * 60)
    print()
    print("  You need a Discord Application Client ID.")
    print("  1. Go to https://discord.com/developers/applications")
    print("  2. Click 'New Application' → name it 'Anghami'")
    print("  3. Copy the 'Application ID' and paste it below")
    print()

    while True:
        try:
            user_input = input("  Enter your Discord Application ID: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Setup cancelled.")
            sys.exit(0)

        if user_input and user_input.isdigit() and len(user_input) >= 15:
            config["discord_client_id"] = user_input
            save_config(config)
            print(f"\n  [OK] Saved! Your Client ID: {user_input}")
            print("  (Stored in: {})".format(_CONFIG_FILE))
            print()
            return user_input
        else:
            print("  [!] That doesn't look like a valid Client ID. It should be a long number (17-20 digits).")
