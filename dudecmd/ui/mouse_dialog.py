"""Add Mouse Step / Edit Mouse Step: a left click at a fixed point, or a slide.

You point at the spot with your own mouse (in the game or anywhere) and tap the mark key.
Void Command keeps the pixel you marked and goes back to it every time; it never looks at
the screen. A slide marks a start and an end and moves along X, then along Y.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from dudecmd import system
from dudecmd.importer.display import key_name
from dudecmd.sequences.mouse import describe
from dudecmd.sequences.recorder import event_token
from dudecmd.store.commands import (
    CLICK_STEP,
    DEFAULT_DELAY_MS,
    MIN_MOUSE_GAP_MS,
    SCREEN_LIMIT,
    SLIDE_STEP,
    SequenceStep,
)
from dudecmd.system.events import HookEvent, SystemProblem
from dudecmd.ui.message_dialog import _chip
from dudecmd.ui.widgets.common import PALETTE, FlowLayout, field_label, label

# Keys you can mark a point with. The key still reaches the game, so these are ones
# Star Citizen leaves unbound to start with.
MARK_KEYS = ("rctrl", "scrolllock", "insert", "pause")
DEFAULT_MARK_KEY = "rctrl"


class _Bridge(QObject):
    event = Signal(object)


class MouseStepDialog(QDialog):
    def __init__(
        self, parent=None, step: SequenceStep | None = None, mark_key: str = DEFAULT_MARK_KEY
    ) -> None:
        super().__init__(parent)
        editing = step is not None
        self.marked = editing  # the Add button waits until a point is marked
        step = step or SequenceStep(CLICK_STEP, delay_after_ms=DEFAULT_DELAY_MS)
        self._delay = max(MIN_MOUSE_GAP_MS, step.delay_after_ms)
        self.setWindowTitle("Edit Mouse Step" if editing else "Add Mouse Step")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 14)
        lay.setSpacing(10)
        lay.addWidget(label(self.windowTitle(), "title"))
        lay.addWidget(
            label(
                "Clicks or drags with the left mouse button at a fixed spot on your screen. "
                "Point at the spot, in the game or anywhere, and tap the mark key. It goes to "
                "that same spot every time, so keep the game's window and resolution as they "
                "are now.",
                "subtitle",
                wrap=True,
            )
        )

        lay.addWidget(label("Step", "section"))
        kinds = QHBoxLayout()
        kinds.setSpacing(0)
        self.kinds = QButtonGroup(self)
        self.kind_buttons: dict[str, QPushButton] = {}
        for i, (kind, text, tip) in enumerate(
            (
                (CLICK_STEP, "Click At", "One left click on a point"),
                (
                    SLIDE_STEP,
                    "Slide",
                    "Hold the left button and move from one point to another, for sliders",
                ),
            )
        ):
            b = QPushButton(text)
            b.setObjectName("segment")
            b.setProperty("edge", "first" if i == 0 else "last")
            b.setCheckable(True)
            b.setMinimumHeight(30)  # segments have no height of their own
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(self._kind_changed)
            self.kinds.addButton(b)
            kinds.addWidget(b, 1)
            self.kind_buttons[kind] = b
        self.kind_buttons[step.type if step.type == SLIDE_STEP else CLICK_STEP].setChecked(True)
        lay.addLayout(kinds)

        lay.addWidget(label("Mark Key", "section"))
        flow = FlowLayout()
        self.mark_group = QButtonGroup(self)
        self.mark_buttons: dict[str, QPushButton] = {}
        for token in MARK_KEYS:
            b = _chip(key_name(token), self.mark_group, flow)
            b.clicked.connect(self._mark_key_changed)
            self.mark_buttons[token] = b
        self.mark_buttons.get(mark_key, self.mark_buttons[DEFAULT_MARK_KEY]).setChecked(True)
        lay.addLayout(flow)
        lay.addWidget(
            label(
                "The key also reaches the game, so pick one that does nothing there.",
                "muted",
                wrap=True,
            )
        )

        lay.addWidget(label("Where", "section"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        self.spins: list[QSpinBox] = []
        values = (step.x, step.y, step.x2, step.y2)
        self.row_labels = []
        for r, name in enumerate(("Point", "End")):
            lbl = field_label(name)
            self.row_labels.append(lbl)
            grid.addWidget(lbl, r, 0)
            for c, axis in enumerate(("X", "Y")):
                spin = QSpinBox()
                spin.setRange(-SCREEN_LIMIT, SCREEN_LIMIT)
                spin.setPrefix(f"{axis}  ")
                spin.setSuffix(" px")
                spin.setValue(values[r * 2 + c])
                spin.setMinimumWidth(130)
                spin.valueChanged.connect(self._typed)
                grid.addWidget(spin, r, 1 + c)
                self.spins.append(spin)
        grid.setColumnStretch(3, 1)
        lay.addLayout(grid)
        self.status = label("", wrap=True)
        lay.addWidget(self.status)
        self.summary = label("", "muted", wrap=True)
        lay.addWidget(self.summary)

        buttons = QDialogButtonBox()
        self.ok = buttons.addButton(
            "Save" if editing else "Add", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.ok.setObjectName("primary")
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addStretch(1)
        lay.addWidget(buttons)

        self._next = 0  # which point the next tap marks: 0 = point/start, 1 = end
        self.hooks = None
        self._bridge = _Bridge()
        self._bridge.event.connect(self._on_event)
        self._listen()
        self._kind_changed()

    # -- listening for the mark key --
    def _listen(self) -> None:
        try:
            self.hooks = system.input_hooks(self._bridge.event.emit)
            self.hooks.start()
        except (SystemProblem, OSError) as exc:
            self.hooks = None
            self._problem = str(exc)
        else:
            self._problem = ""

    def _stop(self) -> None:
        if self.hooks is not None:
            try:
                self.hooks.stop()
            finally:
                self.hooks = None

    def done(self, result: int) -> None:  # accept, reject and closing all end here
        self._stop()
        super().done(result)

    def _on_event(self, e: HookEvent) -> None:
        if e.ours or not e.down or e.kind != "key" or event_token(e) != self.mark_key():
            return
        pos = system.cursor_position()
        if pos is None:
            self._problem = "Couldn't read where the pointer is on this desktop."
            self._update()
            return
        i = self._next if self.kind() == SLIDE_STEP else 0
        for spin, v in zip(self.spins[i * 2 : i * 2 + 2], pos, strict=True):
            spin.blockSignals(True)
            spin.setValue(v)
            spin.blockSignals(False)
        if self.kind() == SLIDE_STEP:
            self._next = 1 - self._next
            self.marked = self.marked or self._next == 0  # both ends marked
        else:
            self.marked = True
        self._update()

    # -- what's chosen --
    def kind(self) -> str:
        return SLIDE_STEP if self.kind_buttons[SLIDE_STEP].isChecked() else CLICK_STEP

    def mark_key(self) -> str:
        return next((t for t, b in self.mark_buttons.items() if b.isChecked()), DEFAULT_MARK_KEY)

    def _kind_changed(self, *_args) -> None:
        slide = self.kind() == SLIDE_STEP
        self.row_labels[0].setText("Start" if slide else "Point")
        for w in (self.row_labels[1], *self.spins[2:]):
            w.setVisible(slide)
        self._next = 0
        self._update()

    def _fit(self) -> None:
        """Grow to fit when the End row shows or a line wraps (never shrink while open)."""
        lay = self.layout()
        lay.activate()
        w = max(self.width(), 560)
        need = lay.heightForWidth(w) if lay.hasHeightForWidth() else lay.sizeHint().height()
        self.resize(w, max(need, self.height() if self.isVisible() else 0))

    def _mark_key_changed(self, *_args) -> None:
        self._update()

    def _typed(self, *_args) -> None:
        self.marked = True  # typing the numbers in counts as marking
        self._update()

    def _update(self) -> None:
        key = key_name(self.mark_key())
        if self._problem:
            self.status.setText(f"⚠ {self._problem} You can type the numbers in instead.")
            self.status.setStyleSheet(f"color: {PALETTE['warning']};")
        else:
            if self.kind() == SLIDE_STEP:
                which = "start" if self._next == 0 else "end"
                text = f"Point at the {which} of the slide and tap {key}."
            else:
                text = f"Point at the spot and tap {key}. Tap again to mark it somewhere else."
            self.status.setText(text)
            self.status.setStyleSheet(f"color: {PALETTE['accent_light']};")
        st = self.step()
        if self.kind() == SLIDE_STEP:
            dx, dy = st.x2 - st.x, st.y2 - st.y
            self.summary.setText(
                describe(st)
                + (
                    ". Holds the left button, moves along X, then along Y, and lets go."
                    if dx and dy
                    else ". Holds the left button, moves, and lets go."
                )
            )
        else:
            self.summary.setText(f"One left click at {st.x}, {st.y}.")
        self.ok.setEnabled(self.marked)
        self._fit()

    def step(self) -> SequenceStep:
        x, y, x2, y2 = (s.value() for s in self.spins)
        slide = self.kind() == SLIDE_STEP
        return SequenceStep(
            self.kind(),
            delay_after_ms=self._delay,
            x=x,
            y=y,
            x2=x2 if slide else 0,
            y2=y2 if slide else 0,
        )

    def apply_to(self, st: SequenceStep) -> None:
        new = self.step()
        st.type, st.x, st.y, st.x2, st.y2 = new.type, new.x, new.y, new.x2, new.y2
        st.delay_after_ms = max(MIN_MOUSE_GAP_MS, st.delay_after_ms)
