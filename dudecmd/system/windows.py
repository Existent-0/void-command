"""Windows: the platform layer's Windows side. See dudecmd/system/__init__.py."""

from __future__ import annotations

import ctypes
import logging
import os
import string
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)

NAME = "Windows"
START_AT_LOGIN_LABEL = "Start with Windows"
EXAMPLE_GAME_FOLDER = r"C:\Program Files\Roberts Space Industries\StarCitizen\LIVE"
IN_PLACE_UPDATES = True
DETACHED_FLAGS = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP

BELOW_NORMAL_PRIORITY_CLASS = 0x4000
THREAD_PRIORITY_HIGHEST = 2
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


# -- the process ---------------------------------------------------------------------------


def physical_cores() -> int:
    try:
        return _win_physical_cores()
    except OSError:
        return max(1, (os.cpu_count() or 2) // 2)


def _win_physical_cores() -> int:
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    relation_processor_core = 0
    size = wintypes.DWORD(0)
    kernel32.GetLogicalProcessorInformationEx(relation_processor_core, None, ctypes.byref(size))
    buf = ctypes.create_string_buffer(size.value)
    if not kernel32.GetLogicalProcessorInformationEx(
        relation_processor_core, buf, ctypes.byref(size)
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    count, offset = 0, 0
    while offset < size.value:
        # SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX: Relationship (DWORD), Size (DWORD), ...
        rel, rec_size = (
            ctypes.c_uint32.from_buffer(buf, offset).value,
            ctypes.c_uint32.from_buffer(buf, offset + 4).value,
        )
        if rel == relation_processor_core:
            count += 1
        offset += rec_size
    return max(1, count)


def lower_process_priority() -> None:
    """Keep recognition out of the game's way."""
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), BELOW_NORMAL_PRIORITY_CLASS)


def raise_current_thread_priority() -> None:
    """For time-critical threads (input hooks, the key executor)."""
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentThread.restype = ctypes.c_void_p
    k.SetThreadPriority(ctypes.c_void_p(k.GetCurrentThread()), THREAD_PRIORITY_HIGHEST)


_MUTEX = None


def single_instance(name: str = r"Local\VoidCommandVoice") -> bool:
    """Only one copy may listen; two would both press keys for the same command.

    Shared by the window and the command-line tool. True when we are the only copy.
    """
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    global _MUTEX
    _MUTEX = kernel32.CreateMutexW(None, False, name)
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def instance_running(name: str = r"Local\VoidCommandVoice") -> bool:
    """Another copy holds this name (single_instance), without taking it."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenMutexW.restype = ctypes.c_void_p
    handle = kernel32.OpenMutexW(0x00100000, False, name)  # SYNCHRONIZE
    if not handle:
        return False
    kernel32.CloseHandle(ctypes.c_void_p(handle))
    return True


def release_single_instance() -> None:
    """Let a new copy start (Restart Now in Settings)."""
    global _MUTEX
    if _MUTEX:
        ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(_MUTEX))
        _MUTEX = None


def prepare_process() -> None:
    pass


def app_identity(app) -> None:
    """Own taskbar button and icon, not python.exe's."""
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Existent0.VoidCommand")


# -- folders ------------------------------------------------------------------------------


def config_root() -> Path:
    return Path(os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming"))


def cache_root() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))


def documents_dir() -> Path:
    """The user's Documents folder (wherever Windows has moved it, e.g. into OneDrive)."""
    try:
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


GAME_FOLDERS = (
    r"Program Files\Roberts Space Industries\StarCitizen\LIVE",
    r"Roberts Space Industries\StarCitizen\LIVE",
    r"StarCitizen\LIVE",
    r"Games\StarCitizen\LIVE",
    r"Games\Roberts Space Industries\StarCitizen\LIVE",
)


def game_folder_candidates() -> list[Path]:
    """Common install locations on every drive."""
    return [Path(f"{d}:\\") / rel for d in string.ascii_uppercase[2:] for rel in GAME_FOLDERS]


def set_start_at_login(on: bool) -> None:
    """HKCU Run entry for this user only."""
    import winreg

    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE)
    with key:
        if on:
            exe = sys.executable if getattr(sys, "frozen", False) else sys.argv[0]
            winreg.SetValueEx(key, "VoidCommand", 0, winreg.REG_SZ, f'"{exe}" --minimized')
        else:
            try:
                winreg.DeleteValue(key, "VoidCommand")
            except FileNotFoundError:
                pass


def after_rename(old_name: str) -> None:
    """Move the "Start with Windows" entry to the new name."""
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE
        ) as key:
            try:
                value, kind = winreg.QueryValueEx(key, old_name)
            except FileNotFoundError:
                return
            winreg.SetValueEx(key, "VoidCommand", 0, kind, value)
            winreg.DeleteValue(key, old_name)
    except OSError:
        pass


# -- what Windows says about the user's preferences -----------------------------------------


def high_contrast_on() -> bool:
    """Windows' own High Contrast (Contrast Themes) is on."""
    try:
        from ctypes import wintypes

        class HIGHCONTRAST(ctypes.Structure):  # noqa: N801 - Windows name
            _fields_ = [
                ("cbSize", wintypes.UINT),
                ("dwFlags", wintypes.DWORD),
                ("lpszDefaultScheme", wintypes.LPWSTR),
            ]

        hc = HIGHCONTRAST()
        hc.cbSize = ctypes.sizeof(HIGHCONTRAST)
        SPI_GETHIGHCONTRAST = 0x0042  # noqa: N806
        if ctypes.windll.user32.SystemParametersInfoW(
            SPI_GETHIGHCONTRAST, hc.cbSize, ctypes.byref(hc), 0
        ):
            return bool(hc.dwFlags & 0x1)  # HCF_HIGHCONTRASTON
    except Exception:
        log.debug("Couldn't ask Windows about high contrast", exc_info=True)
    return False


def animations_on() -> bool:
    """Windows › Accessibility › Visual effects › Animation effects."""
    try:
        on = ctypes.c_int(1)
        SPI_GETCLIENTAREAANIMATION = 0x1042  # noqa: N806
        if ctypes.windll.user32.SystemParametersInfoW(
            SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(on), 0
        ):
            return bool(on.value)
    except Exception:
        log.debug("Couldn't ask Windows about animations", exc_info=True)
    return True


# -- the game window and input ------------------------------------------------------------


def focus_check_available() -> bool:
    return True


def game_focused() -> bool:
    from dudecmd.system import GAME_EXE
    from dudecmd.system import windows_input as ws

    image = ws.process_image(ws.window_pid(ws.foreground_window())) or ""
    return os.path.basename(image).lower() == GAME_EXE


def game_running() -> bool:
    """Is Star Citizen running? (It keeps the binds in memory and writes them back when
    it closes, so the keybind writer waits for it.)"""
    from dudecmd.system import GAME_EXE
    from dudecmd.system import windows_input as ws

    return any(n.lower() == GAME_EXE for n in ws.process_names())


def gremlin_folder():
    """Joystick Gremlin's own folder (its settings and system.log), or None."""
    from pathlib import Path

    p = Path.home() / "Joystick Gremlin"
    return p if p.is_dir() else None


def gremlin_running() -> bool | None:
    """Is Joystick Gremlin running? (joystick_gremlin.exe, any version)"""
    from dudecmd.system import windows_input as ws

    try:
        return any("gremlin" in n.lower() for n in ws.process_names())
    except OSError:
        return None


def keyboard_has_altgr() -> bool:
    from dudecmd.system import windows_input as ws

    try:
        return ws.keyboard_has_altgr()
    except OSError:
        return False


def active_window() -> int:
    """The window in front, to give focus back to later (an interactive overlay)."""
    from dudecmd.system import windows_input as ws

    return ws.foreground_window()


def open_emoji_picker() -> bool:
    from dudecmd.system import windows_input as ws

    return ws.open_emoji_picker()


def own_window_in_front() -> bool:
    """Is one of Void Command's own windows the active one?"""
    from dudecmd.system import windows_input as ws

    return ws.window_pid(ws.foreground_window()) == os.getpid()


def focus_window(handle: int) -> bool:
    from dudecmd.system import windows_input as ws

    return ws.focus_window(handle)


def mouse_button_down() -> bool:
    from dudecmd.system import windows_input as ws

    return ws.mouse_button_down()


def take_foreground(handle: int) -> bool:
    from dudecmd.system import windows_input as ws

    return ws.take_foreground(handle)


def make_sender(only_when_game_focused: bool):
    from dudecmd.system import windows_input as ws

    guard = ws.game_focus_guard if only_when_game_focused else None
    return ws.WindowsSender(), guard, ws.HighResolutionTimer


def cursor_position() -> tuple[int, int] | None:
    from dudecmd.system import windows_input as ws

    return ws.cursor_position()


def char_key(ch: str) -> tuple[str, bool] | None:
    from dudecmd.input.keymap import us_char_key
    from dudecmd.system import windows_input as ws

    if ch == " ":
        return "space", False
    try:
        return ws.char_key(ch)
    except OSError:
        return us_char_key(ch)


# -- pictures of the game, for screen reading ---------------------------------------------


def screen_capture_available() -> bool:
    return True


def grab_game_window(hide: tuple[int, ...] = (), area=None):
    """(picture, (x, y), (width, height)) of the game window's inside, if the game is the
    active window: where the picture starts on screen, and the whole window's size.

    `area` is (left, top, width, height) as fractions of the window, to grab just part of
    it (less to copy, less to read). The windows in `hide` (the overlays) are painted
    over, so they're never read."""
    from dudecmd.system import windows_capture as wc

    if not game_focused():
        return None
    rect = wc.client_rect(wc.foreground_window())
    if rect is None:
        return None
    x, y, full_w, full_h = rect
    w, h = full_w, full_h
    if area is not None:
        fx, fy, fw, fh = area
        x0, y0 = round(fx * full_w), round(fy * full_h)
        x1, y1 = round((fx + fw) * full_w), round((fy + fh) * full_h)
        x0, y0 = max(0, min(full_w - 1, x0)), max(0, min(full_h - 1, y0))
        x, y, w, h = x + x0, y + y0, max(1, min(full_w, x1) - x0), max(1, min(full_h, y1) - y0)
    image = wc.grab(x, y, w, h)
    if image is None:
        return None
    for hwnd in hide:
        r = wc.window_rect(hwnd)
        if r is None:
            continue
        rx, ry, rw, rh = r
        x0, y0 = max(0, rx - x), max(0, ry - y)
        x1, y1 = min(w, rx - x + rw), min(h, ry - y + rh)
        if x1 > x0 and y1 > y0:
            image[y0:y1, x0:x1] = 0
    return image, (x, y), (full_w, full_h)


def input_hooks(callback):
    from dudecmd.system.windows_hooks import LowLevelHooks

    return LowLevelHooks(callback, keyboard=True, mouse=True)
