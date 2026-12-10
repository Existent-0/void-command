"""The Bind Writer: the only code that changes a Star Citizen file (DESIGN.md §12 draft,
spec 3.2).

Rules it keeps:
* Only actionmaps.xml, and in it only <rebind> elements.
* Never while the game runs: changes wait in a queue (queue.py) until it closes.
* A backup before every write (backups.py).
* The smallest change: the file is edited as text, so every line it doesn't touch stays
  exactly as it was. Written to a temporary file beside it, flushed, then swapped in.
* Checked after writing: the result is read back with the importer, and if anything moved
  besides the intended changes, the backup goes back and the write is reported as failed.

Not here yet: Save as Layout File (needs a real exported layout from the game to copy the
format from), and joystick axes, inversion and curves (Epic B, after real before/after
files are recorded in game).
"""

from __future__ import annotations

import html
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from dudecmd.binds.backups import Backups
from dudecmd.binds.combo import Combo
from dudecmd.importer.actionmaps import Rebind, UserActionMaps, parse_actionmaps

PREFIX = {"keyboard": "kb", "mouse": "mo", "joystick": "js", "gamepad": "gp"}


class WriteError(Exception):
    """Nothing was changed (or it was put back). The message says why, for the player."""


@dataclass(frozen=True)
class Change:
    """Set one device slot of one action. combo=None clears the slot (kb1_ )."""

    action_map: str
    action: str
    combo: Combo | None
    device: str = "keyboard"
    instance: int = 1
    activation_mode: str | None = None  # None: leave the game's own

    @property
    def input_text(self) -> str:
        body = self.combo.game_text() if self.combo is not None else " "
        return f"{PREFIX[self.device]}{self.instance}_{body}"

    def to_json(self) -> dict:
        return {
            "action_map": self.action_map,
            "action": self.action,
            "combo": self.combo.game_text() if self.combo else None,
            "device": self.device,
            "instance": self.instance,
            "activation_mode": self.activation_mode,
        }

    @classmethod
    def from_json(cls, d: dict) -> Change:
        combo = d.get("combo")
        return cls(
            d["action_map"],
            d["action"],
            Combo.parse(combo) if combo else None,
            d.get("device", "keyboard"),
            int(d.get("instance", 1)),
            d.get("activation_mode"),
        )


# -- finding things in the text --
def _attr(name: str, value: str) -> str:
    return rf'\b{name}\s*=\s*["\']{re.escape(html.escape(value, quote=True))}["\']'


def _element(text: str, tag: str, name: str, start: int, end: int) -> tuple[int, int, int] | None:
    """(start of the open tag, end of the open tag, end of the element) for the first
    <tag name="..."> between start and end. Self-closing tags end where they open."""
    m = re.compile(rf"<{tag}\b[^>]*{_attr('name', name)}[^>]*?(/?)>", re.DOTALL).search(
        text, start, end
    )
    if not m:
        return None
    if m.group(1) == "/":
        return m.start(), m.end(), m.end()
    close = text.find(f"</{tag}>", m.end(), end)
    if close < 0:
        raise WriteError(f'actionmaps.xml looks damaged near <{tag} name="{name}">.')
    return m.start(), m.end(), close + len(f"</{tag}>")


def _line_indent(text: str, pos: int) -> str:
    line_start = text.rfind("\n", 0, pos) + 1
    m = re.match(r"[ \t]*", text[line_start:pos])
    return m.group(0) if m else ""


def _step(text: str) -> str:
    """The file's own indent step (the game uses one space)."""
    m = re.search(r"\n([ \t]+)<ActionProfiles", text) or re.search(r"\n([ \t]+)<", text)
    return m.group(1) if m else " "


def _profile_span(text: str) -> tuple[int, int]:
    m = re.search(r"<ActionProfiles\b[^>]*>", text)
    if not m:
        return 0, len(text)
    close = text.find("</ActionProfiles>", m.end())
    return m.end(), close if close >= 0 else len(text)


def _rebind_tag(change: Change, indent: str) -> str:
    attrs = f'input="{html.escape(change.input_text, quote=True)}"'
    if change.activation_mode:
        attrs += f' activationMode="{html.escape(change.activation_mode, quote=True)}"'
    return f"{indent}<rebind {attrs}/>"


def _expand(text: str, start: int, open_end: int, tag: str) -> tuple[str, int]:
    """Turn a self-closing <tag .../> into <tag ...></tag> so children can go in.
    Returns the new text and where the closing tag starts."""
    head = text[start:open_end]
    if not head.endswith("/>"):
        close = text.find(f"</{tag}>", open_end)
        return text, close
    indent = _line_indent(text, start)
    opened = head[:-2].rstrip() + ">"
    new = text[:start] + opened + "\n" + indent + f"</{tag}>" + text[open_end:]
    return new, start + len(opened) + 1 + len(indent)


def apply_text(text: str, change: Change) -> str:
    """The file's text with one change made, everything else untouched. New lines use
    the file's own line ending."""
    if "\r\n" in text:
        return _apply_lf(text.replace("\r\n", "\n"), change).replace("\n", "\r\n")
    return _apply_lf(text, change)


def _apply_lf(text: str, change: Change) -> str:
    step = _step(text)
    p_start, p_end = _profile_span(text)
    amap = _element(text, "actionmap", change.action_map, p_start, p_end)
    if amap is None:
        indent = _line_indent(text, p_end) + step if p_end < len(text) else step
        block = (
            f'{indent}<actionmap name="{html.escape(change.action_map, quote=True)}">\n'
            f'{indent}{step}<action name="{html.escape(change.action, quote=True)}">\n'
            f"{_rebind_tag(change, indent + step + step)}\n"
            f"{indent}{step}</action>\n"
            f"{indent}</actionmap>\n"
        )
        line_start = text.rfind("\n", 0, p_end) + 1
        return text[:line_start] + block + text[line_start:]
    a_start, a_open_end, _a_end = amap
    text, a_close = _expand(text, a_start, a_open_end, "actionmap")
    act = _element(text, "action", change.action, a_open_end, a_close)
    map_indent = _line_indent(text, a_start)
    if act is None:
        indent = map_indent + step
        block = (
            f'{indent}<action name="{html.escape(change.action, quote=True)}">\n'
            f"{_rebind_tag(change, indent + step)}\n"
            f"{indent}</action>\n"
        )
        line_start = text.rfind("\n", 0, a_close) + 1
        return text[:line_start] + block + text[line_start:]
    c_start, c_open_end, _c_end = act
    text, c_close = _expand(text, c_start, c_open_end, "action")
    prefix = f"{PREFIX[change.device]}{change.instance}_"
    rb = re.compile(r"<rebind\b[^>]*?/?>", re.DOTALL)
    for m in rb.finditer(text, c_open_end, c_close):
        im = re.search(r'\binput\s*=\s*(["\'])(.*?)\1', m.group(0), re.DOTALL)
        if im and html.unescape(im.group(2)).startswith(prefix):
            new_tag = _rebind_tag(change, "")
            if change.activation_mode is None:  # keep what the slot had
                old_mode = re.search(r'\sactivationMode\s*=\s*(["\']).*?\1', m.group(0))
                if old_mode and change.combo is not None:
                    new_tag = new_tag[:-2] + old_mode.group(0) + "/>"
            return text[: m.start()] + new_tag + text[m.end() :]
    action_indent = _line_indent(text, c_start)
    siblings = list(rb.finditer(text, c_open_end, c_close))
    indent = _line_indent(text, siblings[-1].start()) if siblings else action_indent + step
    line_start = text.rfind("\n", 0, c_close) + 1
    return text[:line_start] + _rebind_tag(change, indent) + "\n" + text[line_start:]


# -- checking --
def _rebinds(parsed: UserActionMaps) -> dict[tuple[str, str, str, int], Rebind]:
    out = {}
    for (amap, action), rbs in parsed.rebinds.items():
        for r in rbs:
            out[(amap, action, r.device, r.instance)] = r
    return out


def _parse(text: str) -> UserActionMaps:
    try:
        return parse_actionmaps(ET.fromstring(text))
    except ET.ParseError as exc:
        raise WriteError(f"actionmaps.xml couldn't be read ({exc}). Nothing was changed.") from exc


def check(before: str, after: str, changes: list[Change]) -> list[str]:
    """Problems, in plain words: each change reads back exactly, and nothing else moved."""
    old, new = _rebinds(_parse(before)), _rebinds(_parse(after))
    expected = dict(old)
    for c in changes:
        expected[(c.action_map, c.action, c.device, c.instance)] = None  # placeholder
    problems = []
    for c in changes:
        key = (c.action_map, c.action, c.device, c.instance)
        got = new.get(key)
        if got is None:
            problems.append(f"{c.action} didn't get its keybind.")
            continue
        want = None if c.combo is None else c.combo
        have = None if got.bind is None else Combo.from_bind(got.bind)
        if c.device == "keyboard" and have != want:
            problems.append(f"{c.action} read back as something else.")
        if c.activation_mode and got.bind and got.bind.activation_mode != c.activation_mode:
            problems.append(f"{c.action} lost its activation mode.")
    for key, r in old.items():
        if key in {(c.action_map, c.action, c.device, c.instance) for c in changes}:
            continue
        nr = new.get(key)
        if nr is None or nr != r:
            problems.append(f"{key[1]} changed without being asked to.")
    for key in new:
        if key not in expected:
            problems.append(f"{key[1]} got a keybind it wasn't meant to.")
    return problems


# -- writing --
def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".actionmaps-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


@dataclass
class Result:
    changed: int
    backup: Path | None


def write_changes(path: Path, changes: list[Change], backups: Backups, summary: str) -> Result:
    """Back up, change, check. Raises WriteError (with the file as it was) on any problem.
    The caller makes sure the game isn't running (queue.py)."""
    if not changes:
        return Result(0, None)
    raw = path.read_bytes()
    try:
        before = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise WriteError("actionmaps.xml isn't plain text. Nothing was changed.") from exc
    _parse(before)  # refuse a damaged file before touching anything
    after = before
    for c in changes:
        after = apply_text(after, c)
    problems = check(before, after, changes)
    if problems:
        raise WriteError("Nothing was changed: " + " ".join(problems[:3]))
    backup = backups.take(path, summary)
    _atomic_write(path, after)
    on_disk = path.read_bytes().decode("utf-8")
    problems = check(before, on_disk, changes)
    if problems:
        _atomic_write(path, before)
        raise WriteError("Your keybinds were put back: " + " ".join(problems[:3]))
    return Result(len(changes), backup)


def save_layout(actionmaps: Path, changes: list[Change], name: str, folder: Path) -> Path:
    """Save as Layout File: a new layout in Controls/Mappings/ (`folder`) holding the
    player's keybinds plus `changes`. Never replaces a file that's there, and never touches
    actionmaps.xml, so it's safe while the game runs. Checked by reading it back."""
    from dudecmd.binds.layout import layout_text, safe_name

    before = actionmaps.read_bytes().decode("utf-8")
    text = layout_text(before, changes, name)
    after = before
    for c in changes:
        after = apply_text(after, c)
    if _rebinds(_parse(text)) != _rebinds(_parse(after)):
        raise WriteError("The layout file didn't come out right, so it wasn't saved.")
    folder.mkdir(parents=True, exist_ok=True)
    base = f"layout_{safe_name(name)}"
    path = folder / f"{base}.xml"
    n = 2
    while path.exists():
        path = folder / f"{base}_{n}.xml"
        n += 1
    _atomic_write(path, text)
    return path


def restore(path: Path, backup: Path, backups: Backups) -> Path:
    """Put a backup back. Takes a backup of the current file first, so it can be undone."""
    text = backup.read_bytes().decode("utf-8")  # before the new backup can prune this one
    current = backups.take(path, "Before restoring a backup")
    _atomic_write(path, text)
    return current
