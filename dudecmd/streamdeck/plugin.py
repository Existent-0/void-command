"""The plug-in file: packing it, handing it to Stream Deck, and checking what's installed.

A .streamDeckPlugin file is a zip holding the plug-in's folder. Void Command packs it from
assets/streamdeck when you press Install, stamped with the app's version and carrying the
theme's fonts, so the plug-in always matches the app that made it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

from dudecmd.store.files import data_root
from dudecmd.streamdeck import PLUGIN_UUID

FILE_NAME = "Void Command.streamDeckPlugin"
PLUGIN_DIR = "Stream Deck Plug-in"  # beside the app, where it's easy to find
FOLDER = f"{PLUGIN_UUID}.sdPlugin"
FONTS = (
    "Lato-Regular.ttf",
    "Lato-Bold.ttf",
    "Lato-OFL.txt",
    "SairaSemiCondensed-SemiBold.ttf",
    "SairaSemiCondensed-OFL.txt",
)
SKIP = {"logs", "__pycache__"}


def _base() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parents[2]


def source_dir() -> Path:
    return _base() / "assets" / "streamdeck" / FOLDER


def fonts_dir() -> Path:
    return _base() / "themes" / "void" / "fonts"


def package_path() -> Path:
    """Where Install and Show Plug-in File put the packed plug-in: its own folder in the
    app's folder. If that can't be written to (installed for all users), or with
    DUDECMD_HOME (tests, dev data), the data folder instead."""
    if not os.environ.get("DUDECMD_HOME"):
        folder = _base() / PLUGIN_DIR
        try:
            folder.mkdir(exist_ok=True)
            probe = folder / ".write-test"
            probe.write_bytes(b"")
            probe.unlink()
            return folder / FILE_NAME
        except OSError:
            pass
    return data_root() / "streamdeck" / FILE_NAME


def plugin_version(app_version: str | None = None) -> str:
    """Stream Deck wants four numbers: 0.13.0 -> 0.13.0.0 (anything after them is dropped)."""
    if app_version is None:
        from dudecmd import __version__ as app_version
    nums = [int(n) for n in re.findall(r"\d+", app_version.split("-")[0].split("+")[0])[:4]]
    nums += [0] * (4 - len(nums))
    return ".".join(map(str, nums))


def build(dest: Path | None = None, app_version: str | None = None) -> Path:
    """Pack the plug-in into a .streamDeckPlugin file and return its path."""
    src = source_dir()
    dest = dest or package_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    manifest["Version"] = plugin_version(app_version)
    tmp = dest.with_suffix(".tmp")
    files: dict[str, Path | bytes] = {}
    for path in sorted(src.rglob("*")):
        rel = path.relative_to(src)
        if path.is_file() and not SKIP & set(rel.parts) and rel.name != "manifest.json":
            files[rel.as_posix()] = path
    files["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    for name in FONTS:
        if (fonts_dir() / name).is_file():
            files[f"ui/fonts/{name}"] = fonts_dir() / name
    # Every folder gets an entry of its own, like Elgato's own packages.
    folders = {""}
    for rel in files:
        parts = rel.split("/")[:-1]
        folders |= {"/".join(parts[: i + 1]) for i in range(len(parts))}
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for folder in sorted(folders):
            z.writestr(f"{FOLDER}/{folder}/" if folder else f"{FOLDER}/", b"")
        for rel, data in sorted(files.items()):
            if isinstance(data, Path):
                z.write(data, f"{FOLDER}/{rel}")
            else:
                z.writestr(f"{FOLDER}/{rel}", data)
    os.replace(tmp, dest)
    return dest


# -- Stream Deck on this PC ---------------------------------------------------------------


def _appdata() -> Path:
    return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")


def installed_dir() -> Path:
    return _appdata() / "Elgato" / "StreamDeck" / "Plugins" / FOLDER


def stream_deck_installed() -> bool:
    """Elgato's Stream Deck app is on this PC (it runs on Windows and macOS only)."""
    from dudecmd import system

    if not system.IS_WINDOWS:
        return False
    program_files = Path(os.environ.get("ProgramFiles") or r"C:\Program Files")
    return (program_files / "Elgato" / "StreamDeck" / "StreamDeck.exe").is_file() or (
        _appdata() / "Elgato" / "StreamDeck"
    ).is_dir()


def installed_version() -> str | None:
    """The version of the plug-in Stream Deck has, or None if it isn't installed."""
    try:
        data = json.loads((installed_dir() / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return str(data.get("Version") or "0") if isinstance(data, dict) else None


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", version)[:4])


def is_older(version: str | None) -> bool:
    """The installed plug-in is older than the one this Void Command brings."""
    return version is not None and _numbers(version) < _numbers(plugin_version())


def install() -> Path:
    """Pack the plug-in and open it: Stream Deck asks whether to install it.
    Raises OSError when Windows has nothing to open it with."""
    path = build()
    os.startfile(str(path))  # noqa: S606 - opens with Stream Deck, which installs it
    return path


def show_file() -> Path:
    """Pack the plug-in and show it in File Explorer, for installing it by hand."""
    path = build()
    # One string, quoted after the comma: a list would quote "/select,..." as a whole,
    # which Explorer doesn't understand when the path has a space, and it opens
    # Documents instead.
    subprocess.Popen(f'explorer /select,"{path}"')  # noqa: S602, S603, S607
    return path
