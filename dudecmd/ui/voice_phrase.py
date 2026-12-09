"""Say a Command: add a voice command by saying it instead of typing it.

Hold the button and say the command three times. When the three agree, that's the
suggestion; when they don't, up to two more tries break the tie. The suggestion is
editable before it's added, and goes through the editor's usual checks.
"""

from __future__ import annotations

from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from dudecmd.matching.normalize import normalize
from dudecmd.ui.widgets.common import PALETTE, label
from dudecmd.ui.widgets.rows import set_icon

TRIES = 3
MAX_TRIES = 5


def pick(heard: list[str]) -> tuple[str, bool]:
    """The most common thing heard, and whether every try agrees on it."""
    said = [h for h in heard if h]
    if not said:
        return "", False
    best, n = Counter(said).most_common(1)[0]
    return best, n == len(heard)


class SayCommandDialog(QDialog):
    def __init__(self, service, bridge, parent=None) -> None:
        super().__init__(parent)
        self.service = service
        self.bridge = bridge
        self.heard: list[str] = []
        self._listening = False
        self.setWindowTitle("Say a Command")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(10)
        lay.addWidget(label("Say a Command", "title"))
        lay.addWidget(
            label(
                f"Hold the button and say the command. Do it {TRIES} times so it's "
                "spelled the way Void Command hears you.",
                "subtitle",
                wrap=True,
            )
        )
        self.talk = QPushButton("Hold to Speak")
        set_icon(self.talk, "mic")
        self.talk.setObjectName("primary")
        self.talk.setMinimumHeight(40)
        self.talk.pressed.connect(self._down)
        self.talk.released.connect(self._up)
        lay.addWidget(self.talk)
        self.status = label("", "muted", wrap=True)
        lay.addWidget(self.status)
        self.tries = QLabel()
        self.tries.setWordWrap(True)
        self.tries.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self.tries)
        lay.addWidget(label("Command", "section"))
        self.phrase = QLineEdit()
        self.phrase.setPlaceholderText("What you said shows here")
        self.phrase.setAccessibleName("Command")
        self.phrase.textChanged.connect(self._can_add)
        self.phrase.returnPressed.connect(self._add)
        lay.addWidget(self.phrase)
        buttons = QHBoxLayout()
        self.again = QPushButton("Start Over")
        self.again.clicked.connect(self._reset)
        buttons.addWidget(self.again)
        buttons.addStretch(1)
        self.add = QPushButton("Add Command")
        self.add.setObjectName("primary")
        self.add.clicked.connect(self._add)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(self.add)
        buttons.addWidget(cancel)
        lay.addLayout(buttons)
        self._reset()

    def result_text(self) -> str:
        return " ".join(self.phrase.text().split())

    # -- talking --
    def _down(self) -> None:
        if len(self.heard) >= MAX_TRIES:
            return
        if not self.service.try_start():
            self.status.setText("The speech model is still loading. Try again in a moment.")
            return
        self._listening = True
        self.status.setText("Listening… let go when you're done.")

    def _up(self) -> None:
        if not self._listening:
            return
        self._listening = False
        self.status.setText("Recognizing…")
        if not self.service.try_stop(lambda t, _m: self.bridge.later(lambda: self._heard(t))):
            self.status.setText("That was too short. Keep holding while you speak.")

    def _heard(self, transcript) -> None:
        if not self.isVisible():
            return
        fillers = tuple(self.service.config["recognition"]["fillers"])
        self.heard.append(normalize(transcript.text or "", fillers))
        self._show()

    # -- showing --
    def _show(self) -> None:
        n = len(self.heard)
        rows = []
        for i, h in enumerate(self.heard, 1):
            text = h or "<i>nothing heard</i>"
            rows.append(f"<span style='color:{PALETTE['muted']}'>{i}.</span>&nbsp; {text}")
        self.tries.setText("<br>".join(rows))
        self.tries.setVisible(bool(rows))
        best, settled = pick(self.heard)
        if best and (settled or n >= MAX_TRIES or n >= TRIES):
            self.phrase.setText(best)
        done = n >= MAX_TRIES or (n >= TRIES and settled)
        if n < TRIES:
            left = TRIES - n
            self.status.setText(f"Say it {left} more time{'s' if left > 1 else ''}.")
        elif not done:
            self.status.setText("Those didn't all match. Say it once more.")
        elif settled:
            self.status.setText("Got it. Change the spelling if you like, then add it.")
        else:
            self.status.setText("Heard a few ways. Pick the closest and fix it if needed.")
        self.talk.setEnabled(not done)
        self.talk.setText(f"Hold to Speak ({n + 1} of {TRIES if n < TRIES else MAX_TRIES})")
        if done:
            self.talk.setText("Done")
            self.phrase.setFocus()
        self._can_add()

    def _reset(self) -> None:
        self.heard = []
        self.phrase.clear()
        self.tries.clear()
        self.tries.setVisible(False)
        self.talk.setEnabled(True)
        self.talk.setText(f"Hold to Speak (1 of {TRIES})")
        self.status.setText("")
        self._can_add()

    def _can_add(self) -> None:
        self.add.setEnabled(bool(self.result_text()))

    def _add(self) -> None:
        if self.result_text():
            self.accept()


def say_row(field: QLineEdit, on_say) -> QHBoxLayout:
    """The "Add a command…" box with a small mic button beside it."""
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(6)
    row.addWidget(field)
    mic = QPushButton()
    set_icon(mic, "mic")
    mic.setToolTip("Say the command instead of typing it")
    mic.setAccessibleName("Say a Command")
    mic.clicked.connect(on_say)
    row.addWidget(mic)
    row.addStretch(1)
    field.say_button = mic  # type: ignore[attr-defined]
    return row


def ask_by_voice(service, bridge, parent) -> str:
    """Open Say a Command; the command to add, or "" if canceled."""
    if bridge is None:
        return ""
    d = SayCommandDialog(service, bridge, parent)
    return d.result_text() if d.exec() == QDialog.DialogCode.Accepted else ""
