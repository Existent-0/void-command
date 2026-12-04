"""Make or edit a voice of your own: name it, then add sounds for each moment it speaks."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from dudecmd.feedback.custom import (
    AUDIO_TYPES,
    NAME_MAX,
    RATE,
    SLOTS,
    Slot,
    VoiceError,
    decode,
    save_voice,
)
from dudecmd.feedback.packs import VoicePack
from dudecmd.ui.widgets.common import PALETTE, label
from dudecmd.ui.widgets.rows import set_icon

PATH_ROLE = Qt.ItemDataRole.UserRole
FILTER = f"Audio files ({' '.join(AUDIO_TYPES)})"


class SlotBox(QFrame):
    """One moment the voice speaks: what it's for, and the sounds for it."""

    def __init__(self, slot: Slot, files: list[Path], parent=None) -> None:
        super().__init__(parent)
        self.slot = slot
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)
        need = "Required" if slot.required else "Optional"
        lay.addWidget(label(f"{slot.title}  ·  {need}", "cardTitle"))
        lay.addWidget(label(slot.text, "muted", wrap=True))
        body = QHBoxLayout()
        body.setSpacing(10)
        self.list = QListWidget()
        self.list.setObjectName("keyList")
        self.list.setFixedHeight(84)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        for f in files:
            self._add(Path(f))
        body.addWidget(self.list, 1)
        side = QVBoxLayout()
        side.setSpacing(6)
        add = QPushButton("Add Sounds…")
        add.clicked.connect(self.pick)
        rm = QPushButton("Remove")
        rm.clicked.connect(self.remove)
        play = QPushButton("Play")
        set_icon(play, "play")
        play.clicked.connect(self.play)
        for b in (add, rm, play):
            b.setFixedWidth(120)
            side.addWidget(b)
        side.addStretch(1)
        body.addLayout(side)
        lay.addLayout(body)

    def _add(self, path: Path) -> None:
        it = QListWidgetItem(path.name)
        it.setData(PATH_ROLE, str(path))
        it.setToolTip(str(path))
        self.list.addItem(it)

    def files(self) -> list[Path]:
        return [Path(self.list.item(i).data(PATH_ROLE)) for i in range(self.list.count())]

    def pick(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, f"Sounds for “{self.slot.title}”", str(Path.home()), FILTER
        )
        for p in paths:
            self._add(Path(p))

    def remove(self) -> None:
        for it in self.list.selectedItems():
            self.list.takeItem(self.list.row(it))

    def play(self) -> None:
        if not self.list.count():
            return
        item = (self.list.selectedItems() or [self.list.item(0)])[0]
        try:
            samples = decode(Path(item.data(PATH_ROLE)))
        except VoiceError as exc:
            QMessageBox.warning(self, "Play", str(exc))
            return
        try:
            import sounddevice as sd

            sd.play(samples.astype("float32") / 32768.0, RATE)
        except Exception:  # no output device: nothing to hear, nothing to break
            pass


class VoiceEditor(QDialog):
    """Name a voice and give it sounds. `pack` edits one you made before."""

    def __init__(self, parent=None, pack: VoicePack | None = None) -> None:
        super().__init__(parent)
        self.pack = pack
        self.saved_name: str | None = None
        title = "Edit Your Voice" if pack else "Make Your Own Voice"
        self.setWindowTitle(title)
        self.resize(640, 720)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 14)
        lay.setSpacing(10)
        lay.addWidget(label(title, "title"))
        lay.addWidget(
            label(
                "Record yourself, a friend, or anything you like, and Void Command will use "
                "it to answer you. Add sounds for each moment below. Short clips of a second "
                "or two work best. If you add several sounds for one moment, a different one "
                "plays each time. WAV, MP3, OGG, FLAC and M4A files all work.",
                "subtitle",
                wrap=True,
            )
        )
        self.name = QLineEdit(pack.name if pack else "")
        self.name.setMaxLength(NAME_MAX)
        self.name.setPlaceholderText("Name your voice, like “Wingman” or “Ship AI”")
        lay.addWidget(self.name)

        inner = QWidget()
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 0, 6, 0)
        il.setSpacing(10)
        self.slots: list[SlotBox] = []
        for s in SLOTS:
            files = (pack.clips.get(s.key) or []) if pack else []
            box = SlotBox(s, files)
            self.slots.append(box)
            il.addWidget(box)
        il.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setObjectName("voiceViewport")
        inner.setObjectName("voicePage")
        scroll.setStyleSheet("QScrollArea, #voiceViewport, #voicePage { background: transparent; }")
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        self.error = label("", wrap=True)
        self.error.setStyleSheet(f"color: {PALETTE['error']};")
        self.error.setVisible(False)
        lay.addWidget(self.error)
        buttons = QDialogButtonBox()
        ok = buttons.addButton("Save Voice", QDialogButtonBox.ButtonRole.AcceptRole)
        ok.setObjectName("primary")
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def sounds(self) -> dict[str, list[Path]]:
        return {box.slot.key: box.files() for box in self.slots}

    def accept(self) -> None:
        try:
            self.setCursor(Qt.CursorShape.WaitCursor)
            save_voice(self.name.text(), self.sounds(), replace=self.pack)
        except (VoiceError, OSError) as exc:
            self.error.setText(str(exc))
            self.error.setVisible(True)
            return
        finally:
            self.unsetCursor()
        self.saved_name = " ".join(self.name.text().split())
        super().accept()
