"""Timing boxes shared by the sequence editor and Record Steps, and "Set All Timings":
change the hold, the pause after, and Wait steps for every step at once."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QSpinBox,
    QVBoxLayout,
)

from dudecmd.store.commands import MAX_HOLD_MS, MAX_RUNTIME_MS
from dudecmd.ui.widgets.common import label

MAX_PAUSE_MS = 10_000  # "then wait" after an action step
TAP_TEXT = "Quick tap"


def hold_box(value: int | None = None) -> QSpinBox:
    """How long to hold a key: 0 shows as "Quick tap"."""
    box = QSpinBox()
    box.setRange(0, MAX_HOLD_MS)
    box.setSingleStep(50)
    box.setSuffix(" ms")
    box.setSpecialValueText(TAP_TEXT)
    box.setToolTip(f"Up to {MAX_HOLD_MS // 1000} seconds. All the way down is a quick tap.")
    box.setValue(value or 0)
    return box


def pause_box(value: int = 0, maximum: int = MAX_PAUSE_MS) -> QSpinBox:
    box = QSpinBox()
    box.setRange(0, maximum)
    box.setSingleStep(50)
    box.setSuffix(" ms")
    box.setValue(value)
    return box


@dataclass
class Timings:
    """What to change. None: leave that as each step has it."""

    hold_ms: int | None = None  # 0 = a quick tap (or the shortest hold the game accepts)
    delay_after_ms: int | None = None
    wait_ms: int | None = None

    def apply(self, steps) -> int:
        """Change the steps in place (SequenceSteps, or anything with the same fields).
        Returns how many changed."""
        from dudecmd.store.commands import ACTION_STEP

        n = 0
        for st in steps:
            before = (st.hold_ms, st.delay_after_ms, getattr(st, "wait_ms", 0))
            if getattr(st, "type", ACTION_STEP) == ACTION_STEP:
                if self.hold_ms is not None:
                    st.hold_ms = self.hold_ms or None
                if self.delay_after_ms is not None:
                    st.delay_after_ms = self.delay_after_ms
            elif self.wait_ms is not None:
                st.wait_ms = self.wait_ms
            n += before != (st.hold_ms, st.delay_after_ms, getattr(st, "wait_ms", 0))
        return n


class SetAllDialog(QDialog):
    """Tick what to change, set the value, Apply."""

    def __init__(self, parent=None, *, hold: int = 0, pause: int = 100, wait: int | None = None):
        super().__init__(parent)
        self.setWindowTitle("Set All Timings")
        lay = QVBoxLayout(self)
        lay.addWidget(
            label(
                "Change every step at once. Only what you tick changes; the rest stays as "
                "each step has it.",
                wrap=True,
            )
        )
        grid = QGridLayout()
        grid.setColumnStretch(2, 1)
        self.hold_on = QCheckBox("Hold each key for")
        self.hold = hold_box(hold)
        self.pause_on = QCheckBox("Then wait")
        self.pause = pause_box(pause)
        rows = [(self.hold_on, self.hold), (self.pause_on, self.pause)]
        self.wait_on = self.wait = None
        if wait is not None:  # the editor has Wait steps; Record Steps doesn't
            self.wait_on = QCheckBox("Wait steps last")
            self.wait = pause_box(wait, MAX_RUNTIME_MS)
            rows.append((self.wait_on, self.wait))
        for r, (check, box) in enumerate(rows):
            grid.addWidget(check, r, 0)
            grid.addWidget(box, r, 1)
            box.setEnabled(False)
            check.toggled.connect(box.setEnabled)
            check.toggled.connect(self._update)
            box.setMinimumWidth(150)
        lay.addLayout(grid)
        lay.addWidget(
            label(
                "Keys Star Citizen needs held down are always held at least as long as the "
                "game needs.",
                "muted",
                wrap=True,
            )
        )
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.apply_btn = self.buttons.addButton("Apply", QDialogButtonBox.ButtonRole.AcceptRole)
        self.apply_btn.setObjectName("primary")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self.setMinimumWidth(420)
        self._update()

    def _update(self, *_args) -> None:
        self.apply_btn.setEnabled(self.timings() != Timings())

    def timings(self) -> Timings:
        return Timings(
            self.hold.value() if self.hold_on.isChecked() else None,
            self.pause.value() if self.pause_on.isChecked() else None,
            self.wait.value() if self.wait_on is not None and self.wait_on.isChecked() else None,
        )
