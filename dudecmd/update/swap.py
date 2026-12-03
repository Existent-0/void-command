"""VoidUpdater: swaps files once Void Command has quit, then starts it again.

Runs as its own small program (built separately, standard library only), started by the
app with the path to a pending.json it wrote:

    VoidUpdater.exe <path to pending.json>

action "update": every file of a changed component is moved to the backup folder, the
new files are moved in, and install.json is rewritten. If any step fails, everything is
put back and the old version starts with a message.

action "rollback": puts the files from the last backup back and removes the ones that
update added.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

RETRIES = 20  # antivirus or Explorer can hold a file for a moment


def _log(pending: dict, text: str) -> None:
    path = pending.get("log")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except OSError:
        pass


def wait_for_exit(pid: int, timeout_s: float = 60.0) -> bool:
    """Wait until the app's process is gone. True if it exited."""
    if not pid:
        return True
    if sys.platform == "win32":
        import ctypes

        synchronize = 0x00100000
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(synchronize, False, pid)
        if not handle:
            return True  # already gone
        try:
            return k32.WaitForSingleObject(handle, int(timeout_s * 1000)) == 0
        finally:
            k32.CloseHandle(handle)
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            os.kill(pid, 0)
        except OSError:
            return True
        time.sleep(0.2)
    return False


def _move(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(RETRIES):
        try:
            if dst.exists():
                dst.unlink()
            shutil.move(str(src), str(dst))
            return
        except PermissionError:
            if attempt == RETRIES - 1:
                raise
            time.sleep(0.25)


def _prune_empty_dirs(root: Path, rels: list[str]) -> None:
    for rel in rels:
        d = (root / rel).parent
        while d != root and d.is_dir():
            try:
                d.rmdir()  # only removes empty folders
            except OSError:
                break
            d = d.parent


def apply_update(pending: dict) -> None:
    """Swap files in. Raises after putting everything back if any step fails."""
    root = Path(pending["install_dir"])
    staged = Path(pending["staged"])
    backup = Path(pending["backup"])
    add: list[str] = pending["add"]
    remove: list[str] = pending["remove"]
    if backup.exists():
        shutil.rmtree(backup)
    backup.mkdir(parents=True)
    moved: list[str] = []
    placed: list[str] = []
    old_install = root / "install.json"
    try:
        for rel in dict.fromkeys(remove + add):  # old files out of the way
            if (root / rel).exists():
                _move(root / rel, backup / "files" / rel)
                moved.append(rel)
        for rel in add:  # new files in
            _move(staged / rel, root / rel)
            placed.append(rel)
        if old_install.exists():
            shutil.copy2(old_install, backup / "install.json")
        tmp = root / "install.json.new"
        tmp.write_text(json.dumps(pending["install_json"], indent=1), encoding="utf-8")
        os.replace(tmp, old_install)
        _prune_empty_dirs(root, remove)
        (backup / "rollback.json").write_text(
            json.dumps(
                {
                    "version": pending.get("from_version"),
                    "replaced_by": pending.get("version"),
                    "placed": placed,
                    "restore": moved,
                }
            ),
            encoding="utf-8",
        )
    except Exception as exc:
        _log(pending, f"update failed, putting the old files back: {exc!r}")
        _undo(root, backup, placed, moved)
        if (backup / "install.json").exists():
            shutil.copy2(backup / "install.json", old_install)
        shutil.rmtree(backup, ignore_errors=True)
        raise


def _undo(root: Path, backup: Path, placed: list[str], moved: list[str]) -> None:
    for rel in reversed(placed):
        try:
            (root / rel).unlink()
        except OSError:
            pass
    for rel in reversed(moved):
        try:
            _move(backup / "files" / rel, root / rel)
        except OSError:
            pass


def apply_rollback(pending: dict) -> None:
    root = Path(pending["install_dir"])
    backup = Path(pending["backup"])
    info = json.loads((backup / "rollback.json").read_text(encoding="utf-8"))
    trash = backup.parent / "rolled-back"
    shutil.rmtree(trash, ignore_errors=True)
    for rel in info["placed"]:
        if (root / rel).exists():
            _move(root / rel, trash / rel)
    for rel in info["restore"]:
        _move(backup / "files" / rel, root / rel)
    if (backup / "install.json").exists():
        shutil.copy2(backup / "install.json", root / "install.json")
    _prune_empty_dirs(root, info["placed"])
    shutil.rmtree(backup, ignore_errors=True)
    shutil.rmtree(trash, ignore_errors=True)


def restart(pending: dict, *args: str) -> None:
    exe = Path(pending["install_dir"]) / pending.get("exe", "VoidCommand.exe")
    if not exe.exists():
        return
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(  # noqa: S603
        [str(exe), *args], cwd=str(exe.parent), creationflags=flags, close_fds=True
    )


def run(pending_path: Path, *, wait: bool = True, start_app: bool = True) -> bool:
    pending = json.loads(Path(pending_path).read_text(encoding="utf-8"))
    action = pending.get("action", "update")
    _log(pending, f"{action} to {pending.get('version')} starting")
    if wait and not wait_for_exit(int(pending.get("pid") or 0)):
        _log(pending, "Void Command didn't close; nothing changed")
        return False
    ok = True
    try:
        if action == "rollback":
            apply_rollback(pending)
        else:
            apply_update(pending)
        _log(pending, f"{action} done")
    except Exception as exc:
        ok = False
        _log(pending, f"{action} failed: {exc!r}")
    finally:
        try:
            Path(pending_path).unlink()
        except OSError:
            pass
    if start_app and pending.get("restart", True):
        restart(pending, "--updated" if ok else "--update-failed")
    return ok


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: VoidUpdater <pending.json>")
        return 2
    return 0 if run(Path(sys.argv[1])) else 1


if __name__ == "__main__":
    sys.exit(main())
