"""Where user data lives, and atomic JSON writes that keep one .bak."""

from __future__ import annotations

import json
import os
from pathlib import Path


def documents_dir() -> Path:
    """The user's Documents folder (wherever Windows has moved it, e.g. into OneDrive)."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [
                    ("d1", wintypes.DWORD),
                    ("d2", wintypes.WORD),
                    ("d3", wintypes.WORD),
                    ("d4", ctypes.c_ubyte * 8),
                ]

            # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
            fid = GUID(
                0xFDD39AD0,
                0x238F,
                0x46AF,
                (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7),
            )
            out = ctypes.c_wchar_p()
            shell32 = ctypes.windll.shell32
            if shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(out)) == 0:
                path = out.value
                ctypes.windll.ole32.CoTaskMemFree(out)
                if path:
                    return Path(path)
        except Exception:  # noqa: S110 - fall back to the usual place
            pass
    return Path.home() / "Documents"


def user_files_root() -> Path:
    """Command sets: Documents\\Void Command, easy to find, back up and share.

    DUDECMD_HOME (tests, dev data) keeps everything in one folder instead.
    """
    env = os.environ.get("DUDECMD_HOME")
    if env:
        return Path(env) / "sets"
    return documents_dir() / "Void Command"


def data_root() -> Path:
    """Settings, cache and logs: %APPDATA%\\VoidCommand (DUDECMD_HOME overrides it)."""
    env = os.environ.get("DUDECMD_HOME")
    if env:
        return Path(env)
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "VoidCommand"


def read_json(path: Path) -> dict | None:
    """Read JSON; if the file is damaged, fall back to the .bak copy."""
    for p in (path, path.with_suffix(path.suffix + ".bak")):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            continue
    return None


def write_json(path: Path, data: dict) -> None:
    """Write a temp file, keep the previous version as .bak, then rename into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if path.exists():
        os.replace(path, path.with_suffix(path.suffix + ".bak"))
    os.replace(tmp, path)


OLD_DATA_NAME = "DudeCommand"  # the app was called Dude Command before 0.8.0
OLD_DOCS_NAME = "Dude Command"


def migrate_old_name(appdata: Path | None = None, documents: Path | None = None) -> list[str]:
    r"""First start after the rename: copy %APPDATA%\DudeCommand and Documents\Dude Command
    to the new names, and point the config at the copied command set.

    Copies, never moves, and never overwrites: if the new folder exists, it is left alone.
    Returns what was copied.
    """
    import shutil

    if os.environ.get("DUDECMD_HOME") and appdata is None:
        return []
    real = appdata is None  # tests pass folders and must not touch the registry
    appdata = appdata or Path(os.environ.get("APPDATA") or str(Path.home() / ".config"))
    documents = documents or documents_dir()
    old_data, new_data = appdata / OLD_DATA_NAME, appdata / "VoidCommand"
    old_docs, new_docs = documents / OLD_DOCS_NAME, documents / "Void Command"
    done: list[str] = []
    if old_data.is_dir() and not new_data.exists():
        shutil.copytree(old_data, new_data, ignore=shutil.ignore_patterns("logs", "cache"))
        done.append(str(new_data))
    if old_docs.is_dir() and not new_docs.exists():
        shutil.copytree(old_docs, new_docs)
        done.append(str(new_docs))
    cfg_path = new_data / "config.json"
    cfg = read_json(cfg_path) if done and cfg_path.is_file() else None
    if cfg is not None:
        chosen = cfg.get("command_set")
        if chosen:
            try:
                rel = Path(chosen).relative_to(old_docs)
                cfg["command_set"] = str(new_docs / rel)
            except ValueError:
                pass
        if cfg.get("ui", {}).get("theme") == "dude":
            cfg["ui"]["theme"] = "void"
        write_json(cfg_path, cfg)
    if done and real:
        _rename_run_entry()
    return done


def _rename_run_entry() -> None:
    """Move the "Start with Windows" entry to the new name."""
    if os.name != "nt":
        return
    try:
        import winreg

        path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE
        ) as key:
            try:
                value, kind = winreg.QueryValueEx(key, OLD_DATA_NAME)
            except FileNotFoundError:
                return
            winreg.SetValueEx(key, "VoidCommand", 0, kind, value)
            winreg.DeleteValue(key, OLD_DATA_NAME)
    except OSError:
        pass
