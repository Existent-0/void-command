# PyInstaller spec: one-folder build (keeps the Qt DLLs replaceable, as LGPL requires).
# Build with:  pyinstaller --noconfirm dudecmd.spec
# assets/, themes/ and models/ are not bundled here: tools/release.py stage copies them
# next to VoidCommand.exe, where the app looks for them, so each can update on its own.
import sys

sys.path.insert(0, "packaging")
from version_info import write as _write_version  # noqa: E402

VERSION_FILE = _write_version()

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

block_cipher = None

a = Analysis(
    ["dudecmd/app.py"],
    pathex=["."],
    # SDL2.dll for joystick push-to-talk ships inside the pysdl2-dll package.
    binaries=[*collect_dynamic_libs("sdl2dll"), *collect_dynamic_libs("ctranslate2")],
    datas=[*collect_data_files("sdl2dll"), *collect_data_files("faster_whisper")],
    hiddenimports=["sdl2", "sdl2dll"],
    excludes=[
        "tkinter",
        "pytest",
        "PyInstaller",
        "hf_xet",
        "PySide6.QtNetwork",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtPdf",
    ],
)
# Qt parts Void Command never uses (QML, Quick, PDF, network, software OpenGL, the
# on-screen keyboard). Dropping them saves ~60 MB; the Qt DLLs that stay are untouched.
DROP_FILES = ("opengl32sw.dll", "qpdf.dll", "qtvirtualkeyboardplugin.dll")
DROP_PREFIXES = ("Qt6Pdf", "Qt6Qml", "Qt6Quick", "Qt6VirtualKeyboard", "Qt6Network")
DROP_FOLDERS = ("networkinformation", "tls", "translations")


def _keep(dest: str) -> bool:
    parts = dest.replace("\\", "/").split("/")
    name = parts[-1]
    if name in DROP_FILES or name.startswith(DROP_PREFIXES):
        return False
    return not any(f in parts[:-1] for f in DROP_FOLDERS if "PySide6" in parts)


a.binaries = [b for b in a.binaries if _keep(b[0])]
a.datas = [d for d in a.datas if _keep(d[0])]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VoidCommand",
    console=False,
    icon="assets/icon.ico",  # made by tools/make_icon.py
    version=VERSION_FILE,
)
coll = COLLECT(exe, a.binaries, a.datas, name="VoidCommand")
