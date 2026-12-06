"""Record steps for a sequence: press the keys as you would in the game, then add them.

Each press becomes a step for the action bound to that key, held as long as you held it,
with the pause before your next press. Where one key does several things in Star Citizen,
pick which one you meant. Timings can be fine-tuned in the editor afterwards.

Left clicks and drags are kept at the spot you made them (Click At and Slide steps), and a
key held while other things happen becomes a Hold Down step and a Let Go step. Any key can
be a Generic Key instead: pressed as it is, whatever it's bound to.
"""

from __future__ import annotations

import time

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from dudecmd import system
from dudecmd.sequences import recorder
from dudecmd.sequences.mouse import describe
from dudecmd.service import VoiceService
from dudecmd.store.commands import CLICK_STEP, HOLD_DOWN, LET_GO, MIN_MOUSE_GAP_MS
from dudecmd.system.events import HookEvent, SystemProblem
from dudecmd.ui.timings import SetAllDialog, hold_box, pause_box
from dudecmd.ui.widgets.common import PALETTE, keep_scroll, label, row
from dudecmd.ui.widgets.rows import set_icon, style_tree

INTRO = (
    "Hit Start and press your keys like you would in the game. You can switch over to Star "
    "Citizen while it records. Come back and hit Stop when you're done. Hold a key, like F "
    "to interact, while you click or press others and it stays held for those steps."
)
SPOTS_TIP = (
    "Left clicks become Click At steps and drags become Slide steps, at the spot on screen "
    "where you made them. Off: a left click records as the game action on your left mouse "
    "button, like firing."
)
LINUX_MOUSE_NOTE = (
    "⚠ On Linux, clicks and drags only keep their spot on an X11 desktop, and this hasn't "
    "had much testing there. It may not work."
)
AFTER = "Change any time below, or right-click a row you didn't mean to record."
GENERIC_TEXT = "Generic Key"
GENERIC_PICK = -1  # combo data: press the key as it is
LEAVE_OUT = -2  # combo data: a key with no keybind, not made generic
OVERLAP_NOTE = (
    "Keys you held down together will be pressed one after the other, since steps run in order."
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
        self.resize(760, 520)
        lay = QVBoxLayout(self)
        lay.addWidget(label(INTRO, wrap=True))
        self.spots = QCheckBox("Record left clicks and drags at their spot on screen")
        self.spots.setToolTip(SPOTS_TIP)
        self.spots.setChecked(bool(service.config["behavior"].get("record_mouse_spots", True)))
        self.spots.toggled.connect(self._spots_toggled)
        lay.addWidget(self.spots)
        if not system.IS_WINDOWS:
            lay.addWidget(label(LINUX_MOUSE_NOTE, "warnText", wrap=True))
        self.toggle = QPushButton("Start Recording")
        self.toggle.setObjectName("primary")
        self.toggle.clicked.connect(self._toggle)
        self.status = label("", "muted", wrap=True)
        top = row(self.toggle, self.status, stretch_end=False)
        top.setStretch(1, 1)  # the status takes the room, not the button
        lay.addLayout(top)
        self.list = QTreeWidget()
        self.list.setHeaderLabels(["Key", "Hold for", "Then wait", "Action"])
        self.list.setRootIsDecorated(False)
        style_tree(self.list, keys=0)
        self.list.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        from PySide6.QtGui import QKeySequence, QShortcut

        rm = QShortcut(QKeySequence("Delete"), self.list)
        rm.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        rm.activated.connect(self.remove_selected)
        h = self.list.header()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for col, width in ((1, 160), (2, 120)):
            h.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            h.resizeSection(col, width)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.list, 1)
        self.note = label("", wrap=True)
        self.note.setVisible(False)
        lay.addWidget(self.note)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.set_all = QPushButton("Set All Timings…")
        set_icon(self.set_all, "timings")
        self.set_all.setToolTip("Change the hold and wait times of every step at once.")
        self.set_all.setEnabled(False)
        self.set_all.clicked.connect(self._set_all)
        self.add_btn = self.buttons.addButton("Add Steps", QDialogButtonBox.ButtonRole.AcceptRole)
        self.add_btn.setObjectName("primary")
        self.add_btn.setEnabled(False)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addLayout(row(self.set_all, self.buttons, stretch_end=False))
        self._bridge = _Bridge()
        self._bridge.event.connect(self._on_event)
        self._clock = QTimer(self)
        self._clock.setInterval(250)
        self._clock.timeout.connect(self._tick)

    def _spots_toggled(self, on: bool) -> None:
        from dudecmd.store.config import save_config

        self.service.config["behavior"]["record_mouse_spots"] = on
        save_config(self.service.config)
        if self.hooks is None and self.events:  # already recorded: show it the new way
            end = max(e.t for e in self.events)
            self.show_presses(recorder.drop_stop_click(recorder.presses(self.events, end)))

    def _build(self, found):
        return recorder.build(
            found, self.service.index.actions, self._rank, mouse_spots=self.spots.isChecked()
        )

    @staticmethod
    def _key_text(r: recorder.Recorded) -> str:
        if r.is_mouse:
            return "Left Click" if r.kind == CLICK_STEP else "Left Drag"
        return r.press.name

    @staticmethod
    def _action_text(r: recorder.Recorded) -> str:
        if r.is_mouse:
            return describe(r.mouse_step())
        if r.is_generic:
            return f"Let go of {r.press.name}" if r.kind == LET_GO else GENERIC_TEXT
        if r.kind == LET_GO and r.partner is not None and r.partner.choices:
            return f"Let go of {r.partner.choices[0][0].label}"
        return r.choices[0][0].label if r.usable else "Not bound in Star Citizen"

    @staticmethod
    def _let_go_name(r: recorder.Recorded, combo: QComboBox) -> str:
        return r.press.name if r.generic else combo.currentText()

    def _pick_box(self, r: recorder.Recorded, pick: int) -> QComboBox:
        """What a key does: one of the actions bound to it, or the key as it is (Generic
        Key). A key with no keybind starts as Leave Out."""
        combo = QComboBox()
        if not r.choices:
            combo.addItem("Leave Out", LEAVE_OUT)
        for n, (action, _bind) in enumerate(r.choices):
            combo.addItem(action.label, n)
            combo.setItemData(combo.count() - 1, action.category, Qt.ItemDataRole.ToolTipRole)
        combo.addItem(GENERIC_TEXT, GENERIC_PICK)
        combo.setItemData(
            combo.count() - 1,
            f"Presses {r.press.name} as it is, whatever it's bound to",
            Qt.ItemDataRole.ToolTipRole,
        )
        at = combo.findData(GENERIC_PICK) if r.generic else combo.findData(pick)
        combo.setCurrentIndex(max(0, at))
        combo.setAccessibleName(f"What {r.press.name} does")
        combo.currentIndexChanged.connect(lambda _i, r=r, c=combo: self._picked(r, c))
        return combo

    def _picked(self, r: recorder.Recorded, combo: QComboBox) -> None:
        was_usable = r.usable
        r.generic = combo.currentData() == GENERIC_PICK
        if r.kind == HOLD_DOWN and r.usable:
            self._let_go_text(r, self._let_go_name(r, combo))
        if r.usable != was_usable:
            # Its timing boxes come and go with it; rebuilt once the list has settled.
            QTimer.singleShot(0, self._refill)

    def _refill(self) -> None:
        with keep_scroll(self.list):
            self._fill_review(self.picks())

    def _let_go_text(self, down: recorder.Recorded, action: str) -> None:
        if down.partner in self.recorded:
            it = self.list.topLevelItem(self.recorded.index(down.partner))
            if it is not None:
                it.setText(3, f"Let go of {action}")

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
        self.set_all.setEnabled(False)
        self.recorded = []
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
            self._tick()

    def _tick(self) -> None:
        """While recording: the presses so far, keys still down shown as held."""
        now = time.perf_counter()
        found = recorder.presses(self.events, now)
        n = len(found)
        self.status.setText(
            f"Recording… {now - self._started:.0f} s, {n} press{'es' if n != 1 else ''}"
        )
        recorded = self._build(found)
        self.list.setUpdatesEnabled(False)
        self.list.clear()
        muted = _color(PALETTE["muted"])
        for i, r in enumerate(recorded):
            down = r.press.up_t >= now
            last = i == len(recorded) - 1
            if r.kind == HOLD_DOWN:
                hold = "holds down"
            elif r.kind == LET_GO:
                hold = "lets go"
            elif r.is_mouse:
                hold = ""
            else:
                hold = "holding…" if down else (_seconds(r.hold_ms) if r.hold_ms else "tap")
            it = QTreeWidgetItem(
                [
                    self._key_text(r),
                    hold,
                    "" if last else _seconds(r.delay_after_ms),
                    self._action_text(r),
                ]
            )
            if not r.usable:
                for col in range(4):
                    it.setForeground(col, muted)
            self.list.addTopLevelItem(it)
        self.list.setUpdatesEnabled(True)
        if recorded:
            self.list.scrollToItem(self.list.topLevelItem(len(recorded) - 1))

    # -- review --
    def _rank(self, action, bind) -> tuple:
        """Where one key does several things: your commands first, then your own binds."""
        has_command = self.service.commands.for_action(action.id) is not None
        return (not has_command, bind.source != "user", action.label)

    def show_presses(self, found: list[recorder.Press]) -> None:
        self.recorded = self._build(found)
        self._fill_review({})

    def _fill_review(self, picks: dict[int, int]) -> None:
        """The recorded presses with their timings and actions, all editable."""
        self.list.clear()
        muted = PALETTE["muted"]
        last = len(self.recorded) - 1
        for i, r in enumerate(self.recorded):
            it = QTreeWidgetItem([self._key_text(r), "", "", ""])
            self.list.addTopLevelItem(it)
            pause = None
            if r.usable and i < last:  # nothing comes after the last one
                pause = pause_box(r.delay_after_ms)
                if r.is_mouse:
                    pause.setMinimum(MIN_MOUSE_GAP_MS)
                pause.valueChanged.connect(lambda v, r=r: setattr(r, "delay_after_ms", v))
                self.list.setItemWidget(it, 2, pause)
            if r.is_mouse or r.kind == LET_GO:
                it.setText(1, "lets go" if r.kind == LET_GO else "")
                it.setText(3, self._action_text(r) if r.usable else "Left out with its key")
                if pause is not None:
                    it.setSizeHint(1, QSize(0, pause.sizeHint().height() + 8))
                if not r.usable:
                    for col in range(4):
                        it.setForeground(col, _color(muted))
            else:
                hold = None
                if r.kind == HOLD_DOWN:
                    it.setText(1, "holds down")
                elif r.usable:
                    hold = hold_box(r.hold_ms)
                    hold.valueChanged.connect(lambda v, r=r: setattr(r, "hold_ms", v or None))
                    self.list.setItemWidget(it, 1, hold)
                else:
                    it.setText(1, _seconds(r.press.held_ms) if r.hold_ms else "tap")
                    it.setText(2, "" if i == last else _seconds(r.delay_after_ms))
                combo = self._pick_box(r, picks.get(i, 0))
                self.list.setItemWidget(it, 3, combo)
                if not r.usable:  # left out: greyed, so the steps that stay stand out
                    for col in range(3):
                        it.setForeground(col, _color(muted))
                # Tall enough for its boxes, so bigger text never clips them.
                boxes = [w for w in (hold, pause, combo) if w is not None]
                tall = max(w.sizeHint().height() for w in boxes) + 8
                it.setSizeHint(1, QSize(0, tall))
        for r in self.recorded:
            if r.kind == HOLD_DOWN and r.partner is not None and r.usable:
                combo = self.list.itemWidget(self.list.topLevelItem(self.recorded.index(r)), 3)
                if isinstance(combo, QComboBox):
                    self._let_go_text(r, self._let_go_name(r, combo))
        usable = sum(r.usable for r in self.recorded)
        notes = []
        if not self.recorded:
            self.status.setText("Nothing was recorded. Hit Start and try again.")
        else:
            self.status.setText(f"{usable} of {len(self.recorded)} can become steps. {AFTER}")
        if any(r.overlapped for r in self.recorded):
            notes.append(OVERLAP_NOTE)
        if usable > self.room:
            notes.append(f"Only the first {self.room} fit in this sequence.")
        self.note.setText(" ".join(notes))
        self.note.setStyleSheet(f"color: {PALETTE['warning']};")
        self.note.setVisible(bool(notes))
        self.add_btn.setEnabled(usable > 0 and self.room > 0)
        self.set_all.setEnabled(usable > 0)

    def _set_all(self) -> None:
        usable = [r for r in self.recorded if r.usable]
        if not usable:
            return
        dlg = SetAllDialog(self, hold=usable[0].hold_ms or 0, pause=usable[0].delay_after_ms)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            dlg.timings().apply(usable)
            with keep_scroll(self.list):
                self._fill_review(self.picks())

    def _menu(self, pos) -> None:
        from PySide6.QtWidgets import QMenu

        it = self.list.itemAt(pos)
        if it is None or self.hooks is not None:  # nothing to remove while recording
            return
        if not it.isSelected():
            self.list.setCurrentItem(it)
        n = len(self.list.selectedItems())
        menu = QMenu(self)
        menu.addAction("Remove" if n == 1 else f"Remove {n} Presses", self.remove_selected)
        menu.exec(self.list.viewport().mapToGlobal(pos))

    def remove_selected(self) -> None:
        """Take out the selected presses. Their time is kept as a wait, so the rest of the
        timing doesn't shift."""
        if self.hooks is not None:
            return
        rows = {self.list.indexOfTopLevelItem(it) for it in self.list.selectedItems()}
        if not rows:
            return
        picks = self.picks()
        kept = [picks.get(i, 0) for i in range(len(self.recorded)) if i not in rows]
        self.recorded = recorder.remove(self.recorded, rows)
        with keep_scroll(self.list):
            self._fill_review(dict(enumerate(kept)))
            # The row that took the removed one's place is picked, so Remove can go again.
            if self.list.topLevelItemCount():
                at = min(min(rows), self.list.topLevelItemCount() - 1)
                self.list.setCurrentItem(self.list.topLevelItem(at))

    def picks(self) -> dict[int, int]:
        """Row -> which of its actions is picked (generic and left-out rows have none)."""
        out = {}
        for i in range(self.list.topLevelItemCount()):
            combo = self.list.itemWidget(self.list.topLevelItem(i), 3)
            if isinstance(combo, QComboBox) and isinstance(combo.currentData(), int):
                if combo.currentData() >= 0:
                    out[i] = combo.currentData()
        return out

    def steps(self):
        return recorder.to_steps(self.recorded, self.picks())

    def done(self, result: int) -> None:
        self.stop()  # never leave the listener running
        super().done(result)


def _color(hex_: str):
    from PySide6.QtGui import QBrush, QColor

    return QBrush(QColor(hex_))
