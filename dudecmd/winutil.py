"""Small Windows helpers: CPU core count and process/thread priority. No-ops elsewhere."""

from __future__ import annotations

import ctypes
import os
import sys

BELOW_NORMAL_PRIORITY_CLASS = 0x4000
THREAD_PRIORITY_HIGHEST = 2


def physical_cores() -> int:
    if sys.platform == "win32":
        try:
            return _win_physical_cores()
        except OSError:
            pass
    logical = os.cpu_count() or 2
    return max(1, logical // 2)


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


def recognition_threads() -> int:
    """4, or half the physical cores, whichever is lower."""
    return max(1, min(4, physical_cores() // 2))


def lower_process_priority() -> None:
    """Keep recognition out of the game's way."""
    if sys.platform != "win32":
        return
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), BELOW_NORMAL_PRIORITY_CLASS)


def raise_current_thread_priority() -> None:
    """For time-critical threads (input hooks, the key executor)."""
    if sys.platform != "win32":
        return
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentThread.restype = ctypes.c_void_p
    k.SetThreadPriority(ctypes.c_void_p(k.GetCurrentThread()), THREAD_PRIORITY_HIGHEST)


_MUTEX = None


def single_instance(name: str = r"Local\VoidCommandVoice") -> bool:
    """Only one copy may listen; two would both press keys for the same command.

    Shared by the window and the command-line tool. True when we are the only copy.
    """
    if sys.platform != "win32":
        return True
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    global _MUTEX
    _MUTEX = kernel32.CreateMutexW(None, False, name)
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def release_single_instance() -> None:
    """Let a new copy start (Restart Now in Settings)."""
    global _MUTEX
    if sys.platform == "win32" and _MUTEX:
        ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(_MUTEX))
        _MUTEX = None
