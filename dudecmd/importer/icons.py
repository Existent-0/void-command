"""Star Citizen's HUD icons for Macro Pad keys, read from the player's own Data.p4k.

Void Command doesn't ship the game's icons. assets/keyart/icons.txt names each icon the
keys use and where it is in Data.p4k; this copies them out into Void Command's cache
folder when keybinds are imported, once per game version. Keys whose icon isn't there
(no game folder yet, or CIG removed it) are drawn with their caption only.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
from dataclasses import asdict
from pathlib import Path

from dudecmd.importer.p4k import P4kArchive, P4kError, fingerprint

log = logging.getLogger(__name__)

SEARCH_UNDER = "data/ui/textures/vector/"
_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")


def list_file() -> Path:
    from dudecmd.streamdeck.plugin import _base

    return _base() / "assets" / "keyart" / "icons.txt"


def parse(text: str) -> dict[str, str]:
    """icons.txt -> {icon name: path in Data.p4k}."""
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, _, path = (p.strip() for p in line.partition("|"))
        if _NAME.match(name) and path.lower().endswith(".svg"):
            out[name] = path
    return out


def wanted() -> dict[str, str]:
    try:
        return parse(list_file().read_text(encoding="utf-8"))
    except OSError as exc:
        log.warning("The key icon list isn't available: %s", exc)
        return {}


def icon_dir(cache_root: Path | None = None) -> Path:
    """%APPDATA%\\VoidCommand\\cache\\keyart, or keyart in cache_root."""
    if cache_root is not None:
        return cache_root / "keyart"
    from dudecmd.store.files import data_root

    return data_root() / "cache" / "keyart"


def stamp(cache_root: Path | None = None) -> str:
    """Changes whenever the icons in the cache change."""
    try:
        return (icon_dir(cache_root) / "stamp.json").read_text(encoding="utf-8")
    except OSError:
        return ""


def _write(path: Path, data: bytes) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def extract_icons(p4k_path: Path, cache_root: Path | None = None) -> int:
    """Copy the icons the keys use out of Data.p4k into the cache. Returns how many are
    there afterwards. Does nothing when the game files and the list haven't changed."""
    names = wanted()
    out = icon_dir(cache_root)
    key = asdict(fingerprint(p4k_path))
    key["list"] = hashlib.sha1(
        json.dumps(names, sort_keys=True).encode(), usedforsecurity=False
    ).hexdigest()
    stamp_file = out / "stamp.json"
    try:
        old = json.loads(stamp_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = None
    if old and {k: old.get(k) for k in key} == key:
        return int(old.get("count", 0))

    archive = P4kArchive(p4k_path)
    found = archive.find(*names.values())
    by_name = {n: found[p] for n, p in names.items() if p in found}
    missing = {n.lower(): n for n in names if n not in by_name}
    if missing:  # moved in a patch: look for the same file name under the UI art
        for entry in archive.iter_entries():
            low = entry.name.replace("\\", "/").lower()
            if not (low.startswith(SEARCH_UNDER) and low.endswith(".svg")):
                continue
            stem = low.rsplit("/", 1)[1][:-4]
            if stem in missing:
                by_name[missing.pop(stem)] = entry
                if not missing:
                    break
    if missing:
        log.warning("Key icons not in this game version: %s", ", ".join(sorted(missing.values())))

    new = out.with_name(out.name + ".new")
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    count = 0
    for name, entry in by_name.items():
        try:
            data = archive.read(entry)
        except (OSError, P4kError) as exc:
            log.warning("Key icon %s couldn't be read: %s", name, exc)
            continue
        (new / f"{name}.svg").write_bytes(data)
        count += 1
    key["count"] = count
    _write(new / "stamp.json", json.dumps(key).encode())
    old_dir = out.with_name(out.name + ".old")
    shutil.rmtree(old_dir, ignore_errors=True)
    if out.exists():
        os.replace(out, old_dir)
    os.replace(new, out)
    shutil.rmtree(old_dir, ignore_errors=True)
    return count


def read_icon(name: str, cache_root: Path | None = None) -> bytes:
    """An icon's SVG from the cache. FileNotFoundError when it isn't there."""
    if not _NAME.match(name):
        raise FileNotFoundError(name)
    return (icon_dir(cache_root) / f"{name}.svg").read_bytes()
