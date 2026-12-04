"""Void Command: push-to-talk voice commands for Star Citizen keybinds."""

__version__ = "0.10.0"

# The creator's Star Citizen referral code: on the splash screen, in About and the README.
REFERRAL_CODE = "STAR-KPRV-4SN6"

# Where Donate (File menu, and the coins in the bottom-right corner) opens. Empty until
# there's a link: Donate then says it's coming soon. Version 1.0 can't be released without
# it (tools/release.py and tests/test_ui.py check).
DONATE_URL = ""


def donations_ready() -> bool:
    return DONATE_URL.startswith("https://")
