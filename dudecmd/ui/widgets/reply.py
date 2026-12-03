"""What Void Command says back when one command or sequence is recognized."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QWidget

from dudecmd.feedback.player import PACK, SILENT, pack_reply

DEFAULT, NONE, CUSTOM = "default", "none", "custom"
OWN_SOUND = "A sound of your own…"


def voice_names() -> list[str]:
    """Every voice that can answer: bundled ones, then the ones you made."""
    from dudecmd.feedback.packs import discover_packs

    try:
        return [p.name for p in discover_packs()]
    except OSError:
        return []


def main_voice_name(service) -> str | None:
    """The voice picked in Settings › Vocal Feedback (the one actually playing)."""
    fb = getattr(service, "feedback", None)
    pack = getattr(getattr(fb, "settings", None), "pack", None)
    if pack is not None:
        return pack.name
    cfg = getattr(service, "config", None) or {}
    return cfg.get("feedback", {}).get("pack")


class ReplyPicker(QWidget):
    """Your main voice (default), any other voice, no reply, or a sound file of your own."""

    changed = Signal(object)  # str | None, as stored in Command.reply / Sequence.reply

    def __init__(self, parent=None, voices=voice_names, main_voice=lambda: None) -> None:
        super().__init__(parent)
        self._voices = voices
        self._main = main_voice
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.combo = QComboBox()
        self.combo.setToolTip(
            "What you hear when this is recognized: your main voice from Settings › Vocal "
            "Feedback, a different voice just for this one, nothing, or a sound file."
        )
        self.combo.activated.connect(self._picked)
        lay.addWidget(self.combo, 1)
        self._value: str | None = None
        self._fill()

    def _fill(self) -> None:
        """Rebuild the list (a voice may have been added since), keeping the choice."""
        self.combo.blockSignals(True)
        self.combo.clear()
        main = self._main()
        self.combo.addItem(f"Current Main Voice ({main})" if main else "Your main voice", DEFAULT)
        self.combo.addItem("No reply", NONE)
        names = self._voices()
        if names:
            self.combo.insertSeparator(self.combo.count())
            for n in names:
                self.combo.addItem(f"{n} voice", pack_reply(n))
        self.combo.insertSeparator(self.combo.count())
        self.combo.addItem(OWN_SOUND, CUSTOM)
        self.combo.blockSignals(False)
        self._show(self._value)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        self._fill()
        super().showEvent(event)

    def value(self) -> str | None:
        return self._value

    def set_value(self, value: str | None) -> None:
        self._value = value or None
        self._show(self._value)

    def _show(self, value: str | None) -> None:
        self.combo.blockSignals(True)
        own = self.combo.findData(CUSTOM)
        self.combo.setItemText(own, OWN_SOUND)
        if value is None:
            self.combo.setCurrentIndex(self.combo.findData(DEFAULT))
        elif value == SILENT:
            self.combo.setCurrentIndex(self.combo.findData(NONE))
        elif value.startswith(PACK):
            i = self.combo.findData(value)
            if i < 0:  # that voice was deleted: say so rather than pretend
                self.combo.addItem(f"{value[len(PACK) :]} voice (missing)", value)
                i = self.combo.count() - 1
            self.combo.setCurrentIndex(i)
        else:
            self.combo.setItemText(own, f"Your sound: {Path(value).name}")
            self.combo.setCurrentIndex(own)
        self.combo.blockSignals(False)

    def _picked(self, _i: int) -> None:
        kind = self.combo.currentData()
        if kind == DEFAULT:
            new = None
        elif kind == NONE:
            new = SILENT
        elif isinstance(kind, str) and kind.startswith(PACK):
            new = kind
        else:
            path, _ = QFileDialog.getOpenFileName(
                self, "Pick a Sound", str(Path.home()), "WAV sounds (*.wav)"
            )
            if not path:
                self._show(self._value)  # cancelled: show the old choice again
                return
            new = str(Path(path))
        self.set_value(new)
        self.changed.emit(new)
