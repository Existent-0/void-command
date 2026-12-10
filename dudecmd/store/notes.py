"""Notes (spec 7A.4): one JSON file per note in <app data>/notes, with a Markdown copy
beside it so a note can be read outside Void Command. Never sent anywhere."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from dudecmd.store.files import data_root

LOOK = {"background": "#14121C", "opacity": 0.85, "font": "Lato", "size": 11}


def notes_dir() -> Path:
    d = data_root() / "notes"
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class Note:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = "Note"
    pinned: bool = False
    # The overlay system reads and writes "geometry" here, like the other overlays' config.
    cfg: dict = field(default_factory=dict)
    look: dict = field(default_factory=lambda: dict(LOOK))
    html: str = ""
    markdown: str = ""

    @classmethod
    def from_json(cls, d: dict) -> Note:
        known = {k: d[k] for k in ("id", "name", "pinned", "cfg", "html", "markdown") if k in d}
        note = cls(**known)
        note.look = {**LOOK, **(d.get("look") or {})}
        return note


def load_notes(folder: Path | None = None) -> list[Note]:
    folder = Path(folder) if folder else notes_dir()
    out = []
    for p in sorted(folder.glob("*.json")):
        try:
            out.append(Note.from_json(json.loads(p.read_text(encoding="utf-8"))))
        except (OSError, ValueError, TypeError):
            continue  # a broken file never stops the others from loading
    return out


def save_note(note: Note, folder: Path | None = None) -> Path:
    """Atomic: a crash mid-save leaves the last good copy."""
    folder = Path(folder) if folder else notes_dir()
    path = folder / f"{note.id}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(note), indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
    (folder / f"{note.id}.md").write_text(note.markdown, encoding="utf-8")
    return path


def delete_note(note_id: str, folder: Path | None = None) -> None:
    folder = Path(folder) if folder else notes_dir()
    for ext in (".json", ".md"):
        (folder / f"{note_id}{ext}").unlink(missing_ok=True)
