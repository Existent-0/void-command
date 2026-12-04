"""Updates from GitHub Releases: check, download only changed components, swap on restart.

See docs/UPDATES.md. The GitHub repository and the public half of the release signing key
live here; the private half is a GitHub Actions secret (UPDATE_SIGNING_KEY) and is never
in the repository.
"""

REPO = "Existent-0/void-command"
PUBLIC_KEY = bytes.fromhex("db6bd521ba0d82dfa22a122489500c08ef63291879dd559959656d2123d8d3fe")
UPDATER_EXE = "VoidUpdater.exe"
UPDATES_TAG = "update-files"  # the shared release holding update.json and component zips
APP_EXE = "VoidCommand.exe"
