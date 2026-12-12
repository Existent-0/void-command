"""Void Command: push-to-talk voice commands for Star Citizen keybinds."""

__version__ = "0.15.0"

# The creator's Star Citizen referral code: on the splash screen, in About and the README.
REFERRAL_CODE = "STAR-KPRV-4SN6"

# The creator's Ko-fi page, which Donate (the coins in the bottom-right corner) opens.
# Version 1.0 can't be released without it (tools/release.py and tests/test_ui.py check).
DONATE_URL = "https://ko-fi.com/existent_0"


def donations_ready() -> bool:
    """True once DONATE_URL is a Ko-fi page."""
    import re

    return re.fullmatch(r"https://ko-fi\.com/[A-Za-z0-9_]+/?", DONATE_URL) is not None
