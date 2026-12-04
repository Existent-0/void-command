"""Record steps for a sequence: press the keys as you would in the game, then add them.

Each press becomes a step for the action bound to that key, held as long as you held it,
with the pause before your next press. Where one key does several things in Star Citizen,
pick which one you meant. Timings can be fine-tuned in the editor afterwards.
"""

from __future__ import annotations

import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from dudecmd.sequences import recorder
from dudecmd.service import VoiceService
from dudecmd.system.events import HookEvent, SystemProblem
from dudecmd.ui.widgets.common import PALETTE, label, row

INTRO = (
    "Press Start, then press your keys the way you would in the game. You can switch to "
    "Star Citizen while it records. Come back and press Stop when you're done. Each key "
    "becomes a step, held as long as you held it, and you can fine-tune the timings "
    "afterwards."
)
OVERLAP_NOTE = (
    "Steps run one after another, so keys you held at the same time will be pressed one "
    "after the other."
)


class _Bridge(QObject):
    """Hands events from the input thread to the window."""

    event = Signal(object)


def _seconds(ms: int) -> str:
    return f"{ms} ms" if ms < 1000 else f"{ms / 1000:.1f} s"


class RecordDialog(QDialog):
    def __init__(self, service: VoiceService, room: int, parent=None) -> None:
        super().__init__(parent)
        self.service = service
        self.room = room  # how many more action steps the sequence can take
        self.events: list[HookEvent] = []
        self.recorded: list[recorder.Recorded] = []
        self.hooks = None
        self._started = 0.0
        self.setWindowTitle("Record Steps")
        self.resize(640, 480)
        lay = QVBoxLayout(self)
        lay.addWidget(label(INTRO, wrap=True))
        self.toggle = QPushButton("Start Recording")
        self.toggle.setObjectName("primary")
        self.toggle.clicked.connect(self._toggle)
        self.status = label("", "muted", wrap=True)
        lay.addLayout(row(self.toggle, self.status))
        self.list = QTreeWidget()
        self.list.setHeaderLabels(["Key", "Held", "Then wait", "Action"])
        self.list.setRootIsDecorated(False)
        h = self.list.header()
        for col in (0, 1, 2):
            h.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.list, 1)
        self.note = label("", wrap=True)
        self.note.setVisible(False)
        lay.addWidget(self.note)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.add_btn = self.buttons.addButton("Add Steps", QDialogButtonBox.ButtonRole.AcceptRole)
        self.add_btn.setObjectName("primary")
        self.add_btn.setEnabled(False)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self._bridge = _Bridge()
        self._bridge.event.connect(self._on_event)
        self._clock = QTimer(self)
        self._clock.setInterval(250)
        self._clock.timeout.connect(self._tick)

    # -- recording --
    def _toggle(self) -> None:
        if self.hooks is None:
            self.start()
        else:
            self.stop()

    def start(self) -> None:
        from dudecmd import system

        self.events.clear()
        self.list.clear()
        self.note.setVisible(False)
        self.add_btn.setEnabled(False)
        try:
            self.hooks = system.input_hooks(self._bridge.event.emit)
            self.hooks.start()
        except (SystemProblem, OSError) as exc:
            self.hooks = None
            self.status.setText(str(exc))
            self.status.setStyleSheet(f"color: {PALETTE['error']};")
            return
        self._started = time.perf_counter()
        self.toggle.setText("Stop Recording")
        self.toggle.setObjectName("danger")
        self.toggle.style().polish(self.toggle)
        self.status.setStyleSheet("")
        self._tick()
        self._clock.start()

    def stop(self) -> None:
        if self.hooks is None:
            return
        end = time.perf_counter()
        try:
            self.hooks.stop()
        finally:
            self.hooks = None
            self._clock.stop()
        self.toggle.setText("Record Again")
        self.toggle.setObjectName("primary")
        self.toggle.style().polish(self.toggle)
        found = recorder.drop_stop_click(recorder.presses(self.events, end))
        self.show_presses(found)

    def _on_event(self, e: HookEvent) -> None:
        if self.hooks is not None:
            self.events.append(e)

    def _tick(self) -> None:
        n = len(recorder.presses(self.events))
        secs = time.perf_counter() - self._started
        self.status.setText(f"Recording… {secs:.0f} s, {n} key press{'es' if n != 1 else ''}")

    # -- review --
    def _rank(self, action, bind) -> tuple:
        """Where one key does several things: your commands first, then your own binds."""
        has_command = self.service.commands.for_action(action.id) is not None
        return (not has_command, bind.source != "user", action.label)

    def show_presses(self, found: list[recorder.Press]) -> None:
        self.recorded = recorder.build(found, self.service.index.actions, self._rank)
        self.list.clear()
        muted = PALETTE["muted"]
        for r in self.recorded:
            it = QTreeWidgetItem(
                [
                    r.press.name,
                    _seconds(r.hold_ms) if r.hold_ms else "tap",
                    _seconds(r.delay_after_ms),
                    "",
                ]
            )
            self.list.addTopLevelItem(it)
            if r.usable:
                combo = QComboBox()
                for action, _bind in r.choices:
                    combo.addItem(action.label, action.id)
                    combo.setItemData(
                        combo.count() - 1, action.category, Qt.ItemDataRole.ToolTipRole
                    )
                self.list.setItemWidget(it, 3, combo)
            else:
                it.setText(3, "Not bound in Star Citizen, skipped")
                for col in range(4):
                    it.setForeground(col, _color(muted))
        usable = sum(r.usable for r in self.recorded)
        notes = []
        if not self.recorded:
            self.status.setText("Nothing was recorded. Press Start and try again.")
        else:
            self.status.setText(f"{usable} of {len(self.recorded)} presses can become steps.")
        if any(r.overlapped for r in self.recorded):
            notes.append(OVERLAP_NOTE)
        if usable > self.room:
            notes.append(f"Only the first {self.room} fit in this sequence.")
        self.note.setText(" ".join(notes))
        self.note.setStyleSheet(f"color: {PALETTE['warning']};")
        self.note.setVisible(bool(notes))
        self.add_btn.setEnabled(usable > 0 and self.room > 0)

    def picks(self) -> dict[int, int]:
        out = {}
        for i in range(self.list.topLevelItemCount()):
            combo = self.list.itemWidget(self.list.topLevelItem(i), 3)
            if isinstance(combo, QComboBox):
                out[i] = combo.currentIndex()
        return out

    def steps(self):
        return recorder.to_steps(self.recorded, self.picks())

    def done(self, result: int) -> None:
        self.stop()  # never leave the listener running
        super().done(result)


def _color(hex_: str):
    from PySide6.QtGui import QBrush, QColor

    return QBrush(QColor(hex_))
