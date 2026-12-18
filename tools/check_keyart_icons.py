"""After a game patch: is every Macro Pad key icon still in the game where icons.txt says?

    python tools/check_keyart_icons.py                  # the game folder from your settings
    python tools/check_keyart_icons.py "D:/Games/StarCitizen/LIVE"

Void Command reads the game's HUD icons from the player's Data.p4k (assets/keyart/icons.txt
names each one and its path). An icon that moved is still found by its file name, but
update its path here. One that's gone needs another icon in keys.txt.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    from dudecmd.importer.channel import P4K_NAME
    from dudecmd.importer.icons import SEARCH_UNDER, wanted
    from dudecmd.importer.p4k import P4kArchive

    if len(sys.argv) > 1:
        channel = Path(sys.argv[1])
    else:
        from dudecmd.store.config import load_config

        folder = load_config().get("active_channel")
        if not folder:
            sys.exit("No game folder in your settings. Pass it: check_keyart_icons.py <folder>")
        channel = Path(folder)
    names = wanted()
    archive = P4kArchive(channel / P4K_NAME)
    found = archive.find(*names.values())
    lost = {n.lower(): n for n, p in names.items() if p not in found}
    moved: dict[str, str] = {}
    if lost:
        for e in archive.iter_entries():
            low = e.name.replace("\\", "/").lower()
            stem = low.rsplit("/", 1)[-1][:-4]
            if low.startswith(SEARCH_UNDER) and low.endswith(".svg") and stem in lost:
                moved[lost.pop(stem)] = e.name.replace("\\", "/")
    print(f"{len(names) - len(moved) - len(lost)} of {len(names)} icons where icons.txt says.")
    for n, p in sorted(moved.items()):
        print(f"  MOVED  {n} | {p}")
    for n in sorted(lost.values()):
        print(f"  GONE   {n}")
    if moved or lost:
        sys.exit(1)


if __name__ == "__main__":
    main()
