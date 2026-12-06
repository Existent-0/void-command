"""Where user data lives, and atomic JSON writes that keep one .bak."""

from __future__ import annotations

import json
import os
from pathlib import Path


def documents_dir() -> Path:
    """The user's Documents folder, wherever the system keeps it."""
    from dudecmd import system

    return system.documents_dir()


def user_files_root() -> Path:
    """Command sets: Documents\\Void Command, easy to find, back up and share.

    DUDECMD_HOME (tests, dev data) keeps everything in one folder instead.
    """
    env = os.environ.get("DUDECMD_HOME")
    if env:
        return Path(env) / "sets"
    return documents_dir() / "Void Command"


def data_root() -> Path:
    """Settings, cache and logs: %APPDATA%\\VoidCommand on Windows, ~/.config/VoidCommand
    on Linux (DUDECMD_HOME overrides it)."""
    env = os.environ.get("DUDECMD_HOME")
    if env:
        return Path(env)
    from dudecmd import system

    return system.config_root() / "VoidCommand"


def read_json(path: Path) -> dict | None:
    """Read a JSON object; if the file is damaged (or isn't an object), fall back to the
    .bak copy."""
    for p in (path, path.with_suffix(path.suffix + ".bak")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):  # anything else is damaged: try the backup
            return data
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
    if appdata is None:
        from dudecmd import system

        appdata = system.config_root()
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
    """Move the old start-at-login entry to the new name."""
    from dudecmd import system

    system.after_rename(OLD_DATA_NAME)
