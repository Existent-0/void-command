"""Keeps Windows and Linux in step: system-specific code stays in dudecmd/system/, and
both sides of it offer the same things. If one of these fails after a change, move the
system-specific part into dudecmd/system/windows.py and linux.py (see its __init__)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "dudecmd"
SYSTEM = ROOT / "system"
# The updater is a separate Windows-only program (VoidUpdater.exe).
ALLOWED = {ROOT / "update" / "swap.py"}
FORBIDDEN = re.compile(r"sys\.platform|os\.name\b|\bwinreg\b|windll|WinDLL|\bwintypes\b|\bfcntl\b")


def test_system_specific_code_stays_in_the_system_package():
    offenders = []
    for path in sorted(ROOT.rglob("*.py")):
        if SYSTEM in path.parents or path in ALLOWED:
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if FORBIDDEN.search(line.split("#", 1)[0]):
                offenders.append(f"{path.relative_to(ROOT.parent)}:{n}: {line.strip()}")
    assert not offenders, "Use dudecmd.system instead:\n" + "\n".join(offenders)


def _top_level_names(path: Path) -> set[str]:
    names = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.FunctionDef | ast.ClassDef):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def test_windows_and_linux_offer_the_same_things():
    used = set(re.findall(r"_impl\.(\w+)", (SYSTEM / "__init__.py").read_text(encoding="utf-8")))
    assert used, "dudecmd/system/__init__.py should forward to _impl"
    for side in ("windows", "linux"):
        missing = used - _top_level_names(SYSTEM / f"{side}.py")
        assert not missing, f"dudecmd/system/{side}.py is missing: {sorted(missing)}"


def test_the_layer_loads_and_answers():
    from dudecmd import system

    assert system.NAME in ("Windows", "Linux")
    assert system.physical_cores() >= 1
    assert 1 <= system.recognition_threads() <= 4
    assert system.config_root().is_absolute()
    assert isinstance(system.game_folder_candidates(), list)
    assert system.game_focused() in (True, False, None)
