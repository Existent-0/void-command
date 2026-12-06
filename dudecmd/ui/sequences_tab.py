"""Sequences tab: one phrase presses several actions in order ("attack mode").

Left: the list of sequences. Right: name, phrases, the steps (drag to reorder), the
selected step's settings, and Test with a 5-second countdown.

Hold times: every action step is pressed with the game's own timing. For hold actions the
default is the shortest time the game accepts plus a safety margin; the editor won't go
below it and says why.
"""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetrics, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dudecmd import system
from dudecmd.input.activation import CONTINUOUS, HOLD, TAP, TimingSettings
from dudecmd.matching.conflicts import check_phrases, short_word_warning
from dudecmd.pipeline import bind_key, key_label
from dudecmd.sequences.runner import PlannedStep, plan_sequence
from dudecmd.service import VoiceService
from dudecmd.store.commands import (
    ACTION_STEP,
    CLICK_STEP,
    GENERIC,
    MAIN_OVERLAY,
    MAX_ACTIONS,
    MAX_MESSAGE_LEN,
    MAX_MOUSE_STEPS,
    MAX_RUNTIME_MS,
    MAX_STEPS,
    MESSAGE_ICONS,
    MESSAGE_STEP,
    MIN_MOUSE_GAP_MS,
    MOUSE_STEPS,
    OWN_OVERLAY,
    WAIT_STEP,
    Sequence,
    SequenceStep,
)
from dudecmd.ui.commands_tab import ActionPicker
from dudecmd.ui.message_dialog import MESSAGE_COLORS, MessageDialog, swatch
from dudecmd.ui.record_dialog import LINUX_MOUSE_NOTE
from dudecmd.ui.timings import HOLD_LIMIT_TEXT, HoldTime
from dudecmd.ui.widgets.common import (
    EDITOR_NUMBER_W,
    PALETTE,
    FitScroll,
    FlowLayout,
    empty_hint,
    field_label,
    hline,
    keep_scroll,
    label,
    row,
)
from dudecmd.ui.widgets.reply import ReplyPicker, main_voice_name
from dudecmd.ui.widgets.resize import BoxGrip, rows_height
from dudecmd.ui.widgets.rows import set_icon, style_tree

ROLE = Qt.ItemDataRole.UserRole
ADD_SEQUENCE_TIP = "Can be used to combine multiple sequences into a new sequence."
SHARE_FILTER = "Void Command sequences (*.json)"
INTRO = (
    "A sequence presses several actions in order when you say one command. For example, "
    "“attack mode” could set weapons, engines and shields to maximum in one go. It runs "
    "once each time you say it."
)
MINIMUM_NOTE = (
    "Star Citizen requires “hold” functions to be pressed for at least 350 ms to qualify, "
    "while “tap” functions are immediate. For this reason, hold commands have an enforced "
    "minimum hold time."
)


def minimum_text(game_ms: int, minimum_ms: int) -> str:
    """Why a hold step can't be shorter, in plain words."""
    return (
        f"At least {minimum_ms} ms. Star Citizen only registers this hold after {game_ms} ms, "
        f"so {minimum_ms - game_ms} ms is added to be safe. You can make it longer, but "
        "not shorter."
    )


def _seconds(ms: int) -> str:
    return f"{ms} ms" if ms < 1000 else f"{ms / 1000:g} s"


def step_text(ps: PlannedStep | None, step: SequenceStep, number: int, label_: str) -> str:
    if step.type == WAIT_STEP:
        text = f"{number}.  Wait {step.wait_ms} ms"
    elif step.type in MOUSE_STEPS:
        from dudecmd.sequences.mouse import describe

        text = f"{number}.  {describe(step)}"
        if step.delay_after_ms:
            text += f"   · then {step.delay_after_ms} ms"
    elif step.type == MESSAGE_STEP:
        shown = f"{step.icon} {step.message}".strip() if step.icon else step.message
        text = f"{number}.  Message: “{shown or '(empty)'}”"
        if step.overlay == OWN_OVERLAY:
            text += "   · Custom Messages"
    else:
        text = f"{number}.  {label_}"
        if ps is not None and ps.plan is not None:
            p = ps.plan
            if p.family == HOLD:
                text += f"   · hold {p.press_ms} ms (min {p.game_hold_ms + 100} ms)"
            elif p.family == CONTINUOUS or (p.family == TAP and step.hold_ms):
                text += f"   · held {_seconds(p.press_ms)}"
            else:
                text += "   · tap"
            if step.delay_after_ms:
                text += f", then {step.delay_after_ms} ms"
        elif ps is not None:
            text += f"   · ⚠ skipped: {ps.problem}"
    if not step.enabled:
        text += "   (off)"
    return text


class StepList(QListWidget):
    """Steps in order; drag and drop to reorder. A bright line shows where a step will land."""

    reordered = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setDropIndicatorShown(False)  # drawn below, more visibly
        self.drop_y: int | None = None
        self.model().rowsMoved.connect(lambda *_: self.reordered.emit())

    def _slot_y(self, y: int) -> int:
        """The gap between rows nearest to y (viewport coordinates)."""
        best = None
        for i in range(self.count()):
            r = self.visualItemRect(self.item(i))
            for edge in (r.top(), r.bottom() + 1):
                if best is None or abs(edge - y) < abs(best - y):
                    best = edge
        return best if best is not None else 0

    def dragMoveEvent(self, e) -> None:
        super().dragMoveEvent(e)
        self.drop_y = self._slot_y(e.position().toPoint().y())
        self.viewport().update()

    def dragLeaveEvent(self, e) -> None:
        super().dragLeaveEvent(e)
        self.drop_y = None
        self.viewport().update()

    def dropEvent(self, e) -> None:
        self.drop_y = None
        super().dropEvent(e)
        self.viewport().update()

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        if self.drop_y is None:
            return
        from PySide6.QtGui import QPainter, QPen

        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(PALETTE["accent_light"]), 3))
        y = max(2, min(self.drop_y, self.viewport().height() - 2))
        p.drawLine(6, y, self.viewport().width() - 6, y)
        p.setBrush(QColor(PALETTE["accent_light"]))
        p.drawEllipse(2, y - 4, 8, 8)
        p.end()

    def steps(self) -> list[SequenceStep]:
        return [self.item(i).data(ROLE) for i in range(self.count())]


class SequenceEditor(FitScroll):
    changed = Signal()  # saved; list needs a refresh
    show_action = Signal(str)  # open this action on the Commands page

    def __init__(self, service: VoiceService, parent=None) -> None:
        super().__init__(460, parent)
        self.service = service
        self.seq: Sequence | None = None
        self._loading = False
        self.setObjectName("editorScroll")
        body = QWidget()
        self.setWidget(body)
        lay = self.lay = QVBoxLayout(body)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(8)

        self.empty = label("Pick a sequence on the left, or make a new one.", "muted", wrap=True)
        lay.addWidget(self.empty)
        self.body = QWidget()
        bl = QVBoxLayout(self.body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(8)
        lay.addWidget(self.body)
        lay.addStretch(1)

        # name + enabled
        self.name = QLineEdit()
        self.name.setPlaceholderText("Name, e.g. “Attack Mode”")
        self.name.editingFinished.connect(self._name_changed)
        self.enabled = QCheckBox("Enabled")
        self.enabled.toggled.connect(self._enabled_changed)
        bl.addWidget(label("Name", "section"))
        bl.addLayout(row(self.name, self.enabled, stretch_end=False))

        # phrases
        bl.addWidget(label("Sequence Commands", "section"))
        self.phrases = QListWidget()
        self.phrases.setObjectName("phraseList")
        empty_hint(
            self.phrases,
            "No current commands. Type a command below, then say it to run the sequence.",
        )
        from dudecmd.ui.widgets import phrase_modes

        phrase_modes.install(
            self.phrases, lambda: self.seq.phrase_modes if self.seq else {}, self._set_phrase_mode
        )
        bl.addWidget(self.phrases)
        row_h = QFontMetrics(self.phrases.font()).height() + 8
        bl.addWidget(
            BoxGrip(
                self.phrases,
                "sequence_phrases",
                service.config,
                rows_height(self.phrases, 5, row_h),
            )
        )
        self.new_phrase = QLineEdit()
        self.new_phrase.setPlaceholderText("Type a command and press Enter, e.g. “attack mode”")
        self.new_phrase.returnPressed.connect(self._add_phrase)
        add = QPushButton("Add")
        add.clicked.connect(self._add_phrase)
        rm = QPushButton("Remove")
        rm.clicked.connect(self._remove_phrase)
        bl.addLayout(row(self.new_phrase, add, rm, stretch_end=False))
        self.phrase_msg = label("", wrap=True)
        self.phrase_msg.setVisible(False)
        bl.addWidget(self.phrase_msg)
        self.reply = ReplyPicker(
            main_voice=lambda: main_voice_name(service),
            player=lambda: getattr(service, "feedback", None),
        )
        self.reply.changed.connect(self._reply_changed)
        reply_label = field_label("Reply")  # beside the voice, above the line list
        reply_label.setFixedHeight(self.reply.combo.sizeHint().height())
        reply_row = row(reply_label, self.reply, stretch_end=False)
        reply_row.setAlignment(reply_label, Qt.AlignmentFlag.AlignTop)
        bl.addLayout(reply_row)

        # steps
        bl.addWidget(hline())
        bl.addWidget(label("Steps", "section"))
        bl.addWidget(label(MINIMUM_NOTE, "muted", wrap=True))
        self.steps = StepList()
        self.steps.reordered.connect(self._reordered)
        self.steps.currentRowChanged.connect(self._show_step)
        bl.addWidget(self.steps)
        bl.addWidget(BoxGrip(self.steps, "sequence_steps", service.config, 260))
        self.add_action = QPushButton("Add Action…")
        self.add_action.setObjectName("primary")
        set_icon(self.add_action, "plus")
        self.add_action.clicked.connect(self._add_actions)
        self.add_seq = QPushButton("Add Sequence…")
        set_icon(self.add_seq, "layers")
        self.add_seq.setToolTip(ADD_SEQUENCE_TIP)
        self.add_seq.clicked.connect(self._add_sequences)
        self.add_wait = QPushButton("Add Wait")
        set_icon(self.add_wait, "clock")
        self.add_wait.clicked.connect(self._add_wait)
        self.add_msg = QPushButton("Add Message")
        set_icon(self.add_msg, "message")
        self.add_msg.setToolTip("Show a line on the overlay, like “Reload missiles”.")
        self.add_msg.clicked.connect(self._add_message)
        self.record = QPushButton("Record…")
        set_icon(self.record, "record")
        self.record.setToolTip("Press keys the way you would in the game and turn them into steps.")
        self.record.clicked.connect(self._record)
        self.set_all = QPushButton("Set All Timings…")
        set_icon(self.set_all, "timings")
        self.set_all.setToolTip("Change the hold and wait times of every step at once.")
        self.set_all.clicked.connect(self._set_all)
        add_row = FlowLayout()  # wraps when the editor is narrow
        for b in (
            self.add_action,
            self.add_seq,
            self.record,
            self.add_wait,
            self.add_msg,
            self.set_all,
        ):
            add_row.addWidget(b)
        bl.addLayout(add_row)
        self.total = label("", wrap=True)
        bl.addWidget(self.total)

        # selected step: what it does, and buttons that act on it. Also on right-click,
        # with Delete, Ctrl+D and Alt+Up / Alt+Down as shortcuts in the list.
        self.step_box = QWidget()
        sl = QVBoxLayout(self.step_box)
        sl.setContentsMargins(0, 0, 0, 0)
        self.step_title = label("", "section", wrap=True)
        sl.addWidget(self.step_title)
        self.up_btn = QPushButton("Move Up")
        set_icon(self.up_btn, "arrow-up")
        self.up_btn.setToolTip("Move this step up (Alt+Up)")
        self.up_btn.clicked.connect(lambda: self.move_step(-1))
        self.down_btn = QPushButton("Move Down")
        set_icon(self.down_btn, "arrow-down")
        self.down_btn.setToolTip("Move this step down (Alt+Down)")
        self.down_btn.clicked.connect(lambda: self.move_step(1))
        self.dup = QPushButton("Duplicate")
        set_icon(self.dup, "copy")
        self.dup.setToolTip("Add a copy right after it (Ctrl+D)")
        self.dup.clicked.connect(self._duplicate)
        self.del_step = QPushButton("Remove")
        self.del_step.setObjectName("danger")
        set_icon(self.del_step, "trash-red")
        self.del_step.setToolTip("Remove this step (Delete)")
        self.del_step.clicked.connect(self._remove_step)
        sl.addLayout(row(self.up_btn, self.down_btn, self.dup, self.del_step))
        for keys, fn in (
            ("Alt+Up", lambda: self.move_step(-1)),
            ("Alt+Down", lambda: self.move_step(1)),
            ("Delete", self._remove_step),
            ("Ctrl+D", self._duplicate),
        ):
            sc = QShortcut(QKeySequence(keys), self.steps)
            sc.setContext(Qt.ShortcutContext.WidgetShortcut)
            sc.activated.connect(fn)
        self.steps.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.steps.customContextMenuRequested.connect(self._step_menu)
        self.bind_pick = QComboBox()
        self.bind_pick.currentIndexChanged.connect(self._bind_changed)
        self.bind_row = QWidget()
        h = QHBoxLayout(self.bind_row)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(field_label("Key to press"))
        h.addWidget(self.bind_pick, 1)
        sl.addWidget(self.bind_row)
        self.press_info = label("", "muted", wrap=True)
        sl.addWidget(self.press_info)
        self.goto_btn = QPushButton("Show in Commands")
        self.goto_btn.setToolTip("Open this action on the Commands page to see its keybinds.")
        self.goto_btn.clicked.connect(self._goto_action)
        sl.addLayout(row(self.goto_btn))
        self.hold = HoldTime()
        self.hold.setFixedWidth(EDITOR_NUMBER_W)
        self.hold.valueChanged.connect(self._hold_changed)
        self.hold_row = QWidget()
        h = QHBoxLayout(self.hold_row)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(field_label("Hold for"))
        h.addWidget(self.hold)
        h.addStretch(1)
        sl.addWidget(self.hold_row)
        self.delay = QSpinBox()
        self.delay.setFixedWidth(EDITOR_NUMBER_W)
        self.delay.setRange(0, 10_000)
        self.delay.setSingleStep(50)
        self.delay.setSuffix(" ms")
        self.delay.valueChanged.connect(self._delay_changed)
        self.delay_row = QWidget()
        h = QHBoxLayout(self.delay_row)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(field_label("Then wait"))
        h.addWidget(self.delay)
        h.addStretch(1)
        sl.addWidget(self.delay_row)
        self.wait = QSpinBox()
        self.wait.setFixedWidth(EDITOR_NUMBER_W)
        self.wait.setRange(0, MAX_RUNTIME_MS)
        self.wait.setSingleStep(100)
        self.wait.setSuffix(" ms")
        self.wait.valueChanged.connect(self._wait_changed)
        self.wait_row = QWidget()
        h = QHBoxLayout(self.wait_row)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(field_label("Wait for"))
        h.addWidget(self.wait)
        h.addStretch(1)
        sl.addWidget(self.wait_row)
        # message steps
        self.msg_text = QLineEdit()
        self.msg_text.setMaxLength(MAX_MESSAGE_LEN)
        self.msg_text.setPlaceholderText("For example: Reload missiles")
        self.msg_text.textEdited.connect(self._message_changed)
        self.msg_icon = QComboBox()
        for icon, name in MESSAGE_ICONS.items():
            self.msg_icon.addItem(f"{icon}  {name}" if icon else name, icon)
        self.msg_icon.currentIndexChanged.connect(self._message_changed)
        self.msg_color = QComboBox()
        for color, name in MESSAGE_COLORS.items():
            self.msg_color.addItem(name, color)
            if color:
                self.msg_color.setItemIcon(self.msg_color.count() - 1, swatch(color))
        self.msg_color.addItem("Custom…", "custom")
        self.msg_color.activated.connect(self._color_picked)
        self.msg_where = QComboBox()
        self.msg_where.addItem("Command Overlay", MAIN_OVERLAY)
        self.msg_where.addItem("Custom Messages", OWN_OVERLAY)
        self.msg_where.setToolTip(
            "Custom Messages is a second box with its own place, size and look. "
            "Arrange it in Settings › Overlay."
        )
        self.msg_where.currentIndexChanged.connect(self._message_changed)
        self.msg_box = QWidget()
        ml = QVBoxLayout(self.msg_box)
        ml.setContentsMargins(0, 0, 0, 0)
        for text, w in (
            ("Message", self.msg_text),
            ("Icon", self.msg_icon),
            ("Colour", self.msg_color),
            ("Show on", self.msg_where),
        ):
            h = QHBoxLayout()
            h.addWidget(field_label(text))
            h.addWidget(w, 1)
            ml.addLayout(h)
        ml.addWidget(
            label(
                "It shows as the sequence reaches this step and stays as long as that "
                "overlay is set to. It presses nothing.",
                "muted",
                wrap=True,
            )
        )
        self.edit_msg = QPushButton("Edit Message…")
        set_icon(self.edit_msg, "message")
        self.edit_msg.setToolTip("Change it in the message window, with a preview")
        self.edit_msg.clicked.connect(self._edit_message)
        ml.addLayout(row(self.edit_msg))
        sl.addWidget(self.msg_box)
        self.mouse_box = QWidget()
        mb = QVBoxLayout(self.mouse_box)
        mb.setContentsMargins(0, 0, 0, 0)
        from PySide6.QtWidgets import QGridLayout

        from dudecmd.store.commands import SCREEN_LIMIT

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        self.mouse_rows: list[QLabel] = []
        self.mouse_spins: list[QSpinBox] = []
        for r, name in enumerate(("Point", "End")):
            lbl = field_label(name)
            self.mouse_rows.append(lbl)
            grid.addWidget(lbl, r, 0)
            for c, axis in enumerate(("X", "Y")):
                spin = QSpinBox()
                spin.setRange(-SCREEN_LIMIT, SCREEN_LIMIT)
                spin.setPrefix(f"{axis}  ")
                spin.setSuffix(" px")
                spin.setMinimumWidth(120)
                spin.valueChanged.connect(self._mouse_changed)
                grid.addWidget(spin, r, 1 + c)
                self.mouse_spins.append(spin)
        grid.setColumnStretch(3, 1)
        mb.addLayout(grid)
        self.mouse_info = label("", "muted", wrap=True)
        mb.addWidget(self.mouse_info)
        self.mouse_linux = label(LINUX_MOUSE_NOTE, "warnText", wrap=True)
        self.mouse_linux.setVisible(not system.IS_WINDOWS)
        mb.addWidget(self.mouse_linux)
        sl.addWidget(self.mouse_box)
        self.steps.itemDoubleClicked.connect(self._step_double_clicked)
        self.step_on = QCheckBox("Step turned on")
        self.step_on.toggled.connect(self._step_on_changed)
        sl.addWidget(self.step_on)
        bl.addWidget(self.step_box)

        # delete
        bl.addWidget(hline())
        self.msg = label("", wrap=True)
        self.msg.setVisible(False)
        bl.addWidget(self.msg)
        self.delete_btn = QPushButton("Delete Sequence")
        self.delete_btn.setObjectName("danger")
        set_icon(self.delete_btn, "trash-red")
        self.delete_btn.clicked.connect(self._delete)
        bl.addLayout(row(self.delete_btn))

        self._hold_default: int | None = None  # the hold that "not set by hand" means
        self.show_sequence(None)

    # -- show --
    def show_sequence(self, seq: Sequence | None) -> None:
        self.seq = seq
        self.empty.setVisible(seq is None)
        self.body.setVisible(seq is not None)
        if seq is None:
            return
        self._loading = True
        self.name.setText(seq.name)
        self.enabled.setChecked(seq.enabled)
        self.reply.set_value(seq.reply)
        self.phrases.clear()
        for p in seq.phrases:
            self.phrases.addItem(p)
        self._tag_phrases()
        self.phrase_msg.setText("")
        self.phrase_msg.setVisible(False)
        self.msg.setText("")
        self.msg.setVisible(False)
        self._loading = False
        self._fill_steps(0 if seq.steps else -1)

    def _plan(self):
        return plan_sequence(
            self.seq,
            {a.id: a for a in self.service.index.actions},
            self.service.index.activation_modes,
            self._timing(),
        )

    def _timing(self) -> TimingSettings:
        p = self.service.pipeline
        return p.timing if p is not None else TimingSettings.from_config(self.service.config)

    def _pref(self, key: str) -> int:
        from dudecmd.store.config import DEFAULTS

        prefs = self.service.config.get("preferences", {})
        return int(prefs.get(key, DEFAULTS["preferences"][key]))

    def _fill_steps(self, select: int | None = None) -> None:
        cur = self.steps.currentRow() if select is None else select
        planned = {id(ps.step): ps for ps in self._plan().steps}
        place = keep_scroll(self.steps).__enter__()
        self.steps.blockSignals(True)
        self.steps.clear()
        muted = QBrush(QColor(PALETTE["muted"]))
        warn = QBrush(QColor(PALETTE["warning"]))
        for i, st in enumerate(self.seq.steps, 1):
            ps = planned.get(id(st))
            name = self._action_label(st.action_id, st) if st.type == ACTION_STEP else ""
            it = QListWidgetItem(step_text(ps, st, i, name))
            it.setData(ROLE, st)
            if not st.enabled:
                it.setForeground(muted)
            elif ps is not None and not ps.runnable:
                it.setForeground(warn)
            self.steps.addItem(it)
        self.steps.blockSignals(False)
        if self.steps.count():
            self.steps.setCurrentRow(max(0, min(cur, self.steps.count() - 1)))
        place.__exit__(None, None, None)  # your place in the list stays put
        self._show_step(self.steps.currentRow())
        self._show_total()

    def _show_total(self) -> None:
        sp = self._plan()
        n = self.seq.action_count
        text = f"Runs in about {sp.total_ms / 1000:.1f} s · {n} of {MAX_ACTIONS} actions"
        if self.seq.mouse_count:
            text += f" · {self.seq.mouse_count} of {MAX_MOUSE_STEPS} mouse steps"
        color = PALETTE["muted"]
        if sp.too_long:
            text += f" · over the {MAX_RUNTIME_MS // 1000} s limit, it won't run"
            color = PALETTE["error"]
        elif sp.skipped:
            text += f" · {len(sp.skipped)} step(s) will be skipped"
            color = PALETTE["warning"]
        self.total.setText(text)
        self.total.setStyleSheet(f"color: {color};")
        full = len(self.seq.steps) >= MAX_STEPS
        self.add_action.setEnabled(not full and n < MAX_ACTIONS)
        self.record.setEnabled(not full and n < MAX_ACTIONS)
        self.add_wait.setEnabled(not full)
        self.add_msg.setEnabled(not full)
        others = [s for s in self.service.commands.sequences if s is not self.seq and s.steps]
        self.add_seq.setEnabled(not full and bool(others))
        self.dup.setEnabled(not full and self.steps.currentRow() >= 0)
        self.set_all.setEnabled(bool(self.seq.steps))

    def _action_label(self, action_id: str | None, st: SequenceStep | None = None) -> str:
        if action_id == GENERIC:
            return f"Press {key_label(st.bind_choice if st else None)}"
        a = self.service.action(action_id or "")
        return a.label if a else f"{action_id} (not in your game)"

    def _current_step(self) -> SequenceStep | None:
        it = self.steps.currentItem()
        return it.data(ROLE) if it else None

    def _show_step(self, _row: int = -1) -> None:
        st = self._current_step()
        self.step_box.setVisible(st is not None)
        self.del_step.setEnabled(st is not None)
        self.dup.setEnabled(st is not None and len(self.seq.steps) < MAX_STEPS)
        if st is None:
            return
        i = self.steps.currentRow()
        self.up_btn.setEnabled(i > 0)
        self.down_btn.setEnabled(i < len(self.seq.steps) - 1)
        self._loading = True
        is_action = st.type == ACTION_STEP
        is_message = st.type == MESSAGE_STEP
        from dudecmd.ui.access import simple_mode

        self.simple = simple_mode(self.service.config)
        is_mouse = st.type in MOUSE_STEPS
        for w in (self.bind_row, self.press_info, self.delay_row):
            w.setVisible(is_action and not self.simple)
        self.wait_row.setVisible(st.type == WAIT_STEP)
        self.msg_box.setVisible(is_message)
        self.mouse_box.setVisible(is_mouse)
        self.delay.setMinimum(MIN_MOUSE_GAP_MS if is_mouse else 0)
        self.hold_row.setVisible(False)
        self.goto_btn.setVisible(False)
        self.step_on.setChecked(st.enabled)
        if is_message:
            self.step_title.setText("Message")
            self.msg_text.setText(st.message)
            self.msg_icon.setCurrentIndex(max(0, self.msg_icon.findData(st.icon)))
            self._show_color(st.color)
            self.msg_where.setCurrentIndex(max(0, self.msg_where.findData(st.overlay)))
            self._loading = False
            return
        if is_mouse:
            slide = st.type != CLICK_STEP
            self.step_title.setText("Slide" if slide else "Click At")
            self.delay_row.setVisible(not self.simple)
            self.delay.setValue(st.delay_after_ms)
            self.mouse_rows[0].setText("Start" if slide else "Point")
            for w in (self.mouse_rows[1], *self.mouse_spins[2:]):
                w.setVisible(slide)
            for spin, v in zip(self.mouse_spins, (st.x, st.y, st.x2, st.y2), strict=True):
                spin.setValue(v)
            self._mouse_info(st)
            self._loading = False
            return
        if not is_action:
            self.step_title.setText("Wait")
            self.wait.setValue(st.wait_ms)
            self._loading = False
            return
        self.step_title.setText(self._action_label(st.action_id, st))
        self.delay.setValue(st.delay_after_ms)
        a = self.service.action(st.action_id or "")
        self.bind_pick.clear()
        binds = self.service.voice_binds(a) if a else []
        from dudecmd.importer.display import badge

        for b in binds:
            self.bind_pick.addItem(badge(b, self.service.index.devices), bind_key(b))
        i = self.bind_pick.findData(st.bind_choice) if st.bind_choice else 0
        self.bind_pick.setCurrentIndex(max(0, i))
        self.bind_row.setEnabled(len(binds) > 1)
        if st.action_id == GENERIC:  # no keybind to choose: it presses its own key
            self.bind_row.setVisible(False)
        self._show_press(st)
        self._loading = False

    def _goto_action(self) -> None:
        st = self._current_step()
        if st is not None and st.action_id and st.action_id != GENERIC:
            self.show_action.emit(st.action_id)

    def _show_press(self, st: SequenceStep) -> None:
        ps = next((p for p in self._plan().steps if p.step is st), None)
        self.goto_btn.setVisible(False)
        if ps is None or ps.plan is None:
            why = ps.problem if ps else "step is off"
            self.press_info.setText(
                f"This step will be skipped: {why}. Bind the action to a key in Star "
                "Citizen, then press Refresh Binds."
                if ps and st.enabled
                else f"This step will be skipped: {why}."
            )
            self.press_info.setStyleSheet(f"color: {PALETTE['warning']};")
            self.hold_row.setVisible(False)
            self.goto_btn.setVisible(bool(st.enabled and st.action_id not in (None, GENERIC)))
            return
        plan = ps.plan
        self.press_info.setStyleSheet("")
        timing = self._timing()
        if plan.family == HOLD:
            # The shortest hold the game accepts (+ margin) is the spin box's floor.
            floor = plan.game_hold_ms + timing.hold_margin_ms
            self._hold_default = max(floor, timing.default_hold_ms)
            self.hold.setMinimum(floor)
            self.hold.setSpecialValueText("")
            self.hold.setValue(max(floor, st.hold_ms or self._hold_default))
            self.hold_row.setVisible(not getattr(self, "simple", False))
            self.press_info.setText(minimum_text(plan.game_hold_ms, floor))
        elif plan.family == CONTINUOUS:
            self._hold_default = timing.continuous_hold_ms
            self.hold.setMinimum(50)
            self.hold.setSpecialValueText("")
            self.hold.setValue(st.hold_ms or self._hold_default)
            self.hold_row.setVisible(not getattr(self, "simple", False))
            self.press_info.setText(
                "This action keeps working while the key is held, so choose how long to hold it. "
                + HOLD_LIMIT_TEXT
            )
        elif plan.family == TAP and not plan.is_wheel:
            # A quick tap by default; or hold the key down, like holding W to fly forward.
            self._hold_default = 0
            self.hold.setMinimum(0)
            self.hold.setSpecialValueText("Quick tap")
            self.hold.setValue(st.hold_ms or 0)
            self.hold_row.setVisible(not getattr(self, "simple", False))
            self.press_info.setText(
                "This is normally a quick tap. To keep the key held down, like holding forward to "
                "move, set how long to hold it. " + HOLD_LIMIT_TEXT
            )
        else:
            self.press_info.setText("How it's pressed: " + plan.press_text())

    # -- edits --
    def _save(self, refill: bool = True) -> None:
        self.service.commands_changed()
        if refill:
            self._fill_steps()
        self.changed.emit()

    def _name_changed(self) -> None:
        if self._loading or self.seq is None:
            return
        name = self.name.text().strip() or "Sequence"
        if name != self.seq.name:
            self.seq.name = name
            self._save(refill=False)

    def _reply_changed(self, value) -> None:
        if self.seq is None:
            return
        self.seq.reply = value
        self._save(refill=False)

    def _enabled_changed(self, on: bool) -> None:
        if self._loading or self.seq is None:
            return
        self.seq.enabled = on
        self._save(refill=False)

    def _add_phrase(self) -> None:
        text = " ".join(self.new_phrase.text().split())
        if not text or self.seq is None:
            return
        if text.lower() in (p.lower() for p in self.seq.phrases):
            self.new_phrase.clear()
            return
        others = self.service.commands.all_phrases()
        others.pop(self.seq.id, None)
        fillers = tuple(self.service.config["recognition"]["fillers"])
        conflicts = check_phrases(self.seq.id, [text], others, fillers)
        blocking = [c for c in conflicts if c.blocking]
        if blocking:
            other = self.service.target_label(blocking[0].other_command_id)
            self._phrase_feedback(False, f"“{text}” is already used by {other}.")
            return
        self.seq.phrases.append(text)
        self.phrases.addItem(text)
        self.new_phrase.clear()
        notes = []
        if conflicts:
            c = conflicts[0]
            other = self.service.target_label(c.other_command_id)
            notes.append(f"“{text}” is close to “{c.other_phrase}” ({other}). {c.message}")
        notes.append(short_word_warning(text, fillers))
        self._phrase_feedback(True, " ".join(n for n in notes if n))
        self._save(refill=False)

    def _tag_phrases(self) -> None:
        from dudecmd.ui.widgets import phrase_modes

        phrase_modes.tag(self.phrases, self.seq.phrase_modes if self.seq else {})

    def _set_phrase_mode(self, phrase: str, mode: str) -> None:
        if self.seq is None:
            return
        modes = dict(self.seq.phrase_modes)
        if mode:
            modes[phrase] = mode
        else:
            modes.pop(phrase, None)
        self.seq.phrase_modes = modes
        self._tag_phrases()
        self._save(refill=False)

    def move_step(self, delta: int) -> None:
        """Move the selected step up (-1) or down (+1)."""
        if self.seq is None:
            return
        i = self.steps.currentRow()
        j = i + delta
        if i < 0 or not 0 <= j < len(self.seq.steps):
            return
        steps = self.seq.steps
        steps[i], steps[j] = steps[j], steps[i]
        self._save(refill=False)
        self._fill_steps(j)
        self.steps.setFocus()

    def _phrase_feedback(self, ok: bool, msg: str) -> None:
        self.phrase_msg.setStyleSheet(f"color: {PALETTE['warning' if ok else 'error']};")
        self.phrase_msg.setText(msg)
        self.phrase_msg.setVisible(bool(msg))

    def _remove_phrase(self) -> None:
        if self.seq is None:
            return
        for it in self.phrases.selectedItems():
            self.seq.phrases = [p for p in self.seq.phrases if p != it.text()]
            self.seq.phrase_modes.pop(it.text(), None)
            self.phrases.takeItem(self.phrases.row(it))
        self._save(refill=False)

    def _insert(self, steps: list[SequenceStep], defaults: bool = True) -> None:
        room = MAX_STEPS - len(self.seq.steps)
        action_room = MAX_ACTIONS - self.seq.action_count
        mouse_room = MAX_MOUSE_STEPS - self.seq.mouse_count
        kept, dropped = [], 0
        for st in steps[:room]:
            if st.type == ACTION_STEP:
                if action_room <= 0:
                    dropped += 1
                    continue
                action_room -= 1
            if st.type in MOUSE_STEPS:
                if mouse_room <= 0:
                    dropped += 1
                    continue
                mouse_room -= 1
            kept.append(st)
        steps = kept
        if dropped:
            self.msg.setStyleSheet(f"color: {PALETTE['warning']};")
            self.msg.setText(
                f"A sequence can have up to {MAX_ACTIONS} actions and {MAX_MOUSE_STEPS} mouse "
                f"steps; {dropped} weren't added."
            )
            self.msg.setVisible(True)
        if not steps:
            return
        at = self.steps.currentRow() + 1 if self.steps.currentRow() >= 0 else len(self.seq.steps)
        self.seq.steps[at:at] = steps
        if defaults:
            self._default_pauses(steps)
        self.service.commands_changed()
        self._fill_steps(at + len(steps) - 1)
        self.changed.emit()

    def _default_pauses(self, new: list[SequenceStep]) -> None:
        """New action steps pause for your preferred time: one after a quick press, another
        after a held key."""
        fresh = {id(st) for st in new if st.type == ACTION_STEP}
        if not fresh:
            return
        for ps in self._plan().steps:
            if id(ps.step) in fresh:
                held = ps.plan is not None and ps.plan.family in (HOLD, CONTINUOUS)
                ps.step.delay_after_ms = self._pref("after_hold_ms" if held else "after_press_ms")

    def _add_actions(self) -> None:
        dlg = ActionPicker(
            self.service,
            self,
            title="Add steps",
            subtitle="Pick the actions to press, in order. Hold Ctrl or Shift to pick several.",
            mark_added=False,
            ready_only=True,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._insert([SequenceStep(ACTION_STEP, aid) for aid in dlg.chosen()])

    def _record(self) -> None:
        from dudecmd.ui.record_dialog import RecordDialog

        room = min(MAX_ACTIONS - self.seq.action_count, MAX_STEPS - len(self.seq.steps))
        dlg = RecordDialog(self.service, room, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._insert(dlg.steps(), defaults=False)  # keep the recorded timings

    def _step_menu(self, pos) -> None:
        from PySide6.QtWidgets import QMenu

        it = self.steps.itemAt(pos)
        if it is None:
            return
        self.steps.setCurrentItem(it)
        menu = QMenu(self)
        for btn in (self.up_btn, self.down_btn, self.dup, self.del_step):
            act = menu.addAction(btn.text(), btn.click)
            act.setEnabled(btn.isEnabled())
        menu.addSeparator()
        menu.addAction("Set All Timings…", self._set_all)
        menu.exec(self.steps.viewport().mapToGlobal(pos))

    def _set_all(self) -> None:
        from dudecmd.ui.timings import SetAllDialog

        if self.seq is None or not self.seq.steps:
            return
        st = self._current_step()
        actions = [s for s in self.seq.steps if s.type == ACTION_STEP]
        waits = [s for s in self.seq.steps if s.type == WAIT_STEP]
        start = st if st is not None and st.type == ACTION_STEP else (actions or [None])[0]
        dlg = SetAllDialog(
            self,
            hold=(start.hold_ms or 0) if start else 0,
            pause=start.delay_after_ms if start else self._pref("after_press_ms"),
            wait=waits[0].wait_ms if waits else None,  # no Wait steps: nothing to set
        )
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.timings().apply(self.seq.steps):
            self._save()

    def _add_sequences(self) -> None:
        """Copy other sequences' steps in, in the order picked. A copy, not a link: change
        the original later and this one stays as it is."""
        from dudecmd.ui.sequence_chooser import SequenceChooser

        others = [s for s in self.service.commands.sequences if s is not self.seq and s.steps]
        if not others:
            return
        dlg = SequenceChooser(
            self,
            "Add Sequence",
            f"{ADD_SEQUENCE_TIP} Their steps are copied in, added in the order selected.",
            [s.name for s in others],
            "Add",
            checked=set(),
            details=[_seq_detail(s) for s in others],
            ordered=True,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            steps = [copy.deepcopy(st) for i in dlg.chosen() for st in others[i].steps]
            self._insert(steps, defaults=False)  # copies keep their timings

    def _add_message(self) -> None:
        dlg = MessageDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._insert([dlg.step()])

    def _edit_message(self) -> None:
        st = self._current_step()
        if st is None or st.type != MESSAGE_STEP:
            return
        dlg = MessageDialog(self, st)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            dlg.apply_to(st)
            self._save()

    def _step_double_clicked(self, it) -> None:
        st = it.data(ROLE)
        if st is not None and st.type == MESSAGE_STEP:
            self._edit_message()

    def _mouse_info(self, st: SequenceStep) -> None:
        from dudecmd.sequences.mouse import describe

        how = (
            " Holds the left button, moves along X, then along Y, and lets go."
            if st.type != CLICK_STEP
            else ""
        )
        self.mouse_info.setText(
            f"{describe(st)}.{how} It goes to the same spot every time, so keep the game's "
            "window and resolution the same. Record again to put it somewhere new."
        )

    def _mouse_changed(self, *_args) -> None:
        st = self._current_step()
        if self._loading or st is None or st.type not in MOUSE_STEPS:
            return
        st.x, st.y, st.x2, st.y2 = (s.value() for s in self.mouse_spins)
        if st.type == CLICK_STEP:
            st.x2 = st.y2 = 0
        self._save(refill=False)  # refilling would move the cursor while you type
        self._mouse_info(st)
        it = self.steps.currentItem()
        if it is not None:
            it.setText(step_text(None, st, self.steps.currentRow() + 1, ""))

    def _show_color(self, color: str) -> None:
        i = self.msg_color.findData(color)
        if i < 0:  # a custom colour: show it as its own entry before "Custom…"
            for j in range(self.msg_color.count() - 1, -1, -1):
                if str(self.msg_color.itemData(j)).startswith("#") and (
                    self.msg_color.itemData(j) not in MESSAGE_COLORS
                ):
                    self.msg_color.removeItem(j)
            i = self.msg_color.count() - 1
            self.msg_color.insertItem(i, color.upper(), color)
            self.msg_color.setItemIcon(i, swatch(color))
        self.msg_color.setCurrentIndex(i)

    def _color_picked(self, index: int) -> None:
        st = self._current_step()
        if st is None or st.type != MESSAGE_STEP:
            return
        color = self.msg_color.itemData(index)
        if color == "custom":
            from PySide6.QtWidgets import QColorDialog

            c = QColorDialog.getColor(QColor(st.color or "#FFFFFF"), self, "Message Colour")
            if not c.isValid():
                self._show_color(st.color)
                return
            color = c.name().upper()
            self._show_color(color)
        st.color = color
        self._save()

    def _message_changed(self, *_args) -> None:
        st = self._current_step()
        if self._loading or st is None or st.type != MESSAGE_STEP:
            return
        st.message = self.msg_text.text().strip()[:MAX_MESSAGE_LEN]
        st.icon = self.msg_icon.currentData() or ""
        st.overlay = self.msg_where.currentData() or MAIN_OVERLAY
        self._save(refill=False)  # refilling would move the cursor while you type
        it = self.steps.currentItem()
        if it is not None:
            it.setText(step_text(None, st, self.steps.currentRow() + 1, ""))

    def _add_wait(self) -> None:
        self._insert([SequenceStep(WAIT_STEP, wait_ms=self._pref("wait_ms"))])

    def _duplicate(self) -> None:
        st = self._current_step()
        if st is not None:
            self._insert([copy.deepcopy(st)], defaults=False)  # a copy keeps its timings

    def _remove_step(self) -> None:
        st = self._current_step()
        if st is None:
            return
        self.seq.steps = [s for s in self.seq.steps if s is not st]
        self._save()

    def _reordered(self) -> None:
        self.seq.steps = self.steps.steps()
        self._save()

    def _bind_changed(self) -> None:
        st = self._current_step()
        if self._loading or st is None or st.action_id == GENERIC:  # its key is its bind
            return
        data = self.bind_pick.currentData()
        st.bind_choice = None if self.bind_pick.currentIndex() == 0 else data
        self._save()

    def _hold_changed(self, v: int) -> None:
        st = self._current_step()
        if self._loading or st is None:
            return
        # At your default, store nothing: it follows your Preferences (and the game).
        st.hold_ms = None if v == self._hold_default or v == 0 else v
        self._save()

    def _delay_changed(self, v: int) -> None:
        st = self._current_step()
        if self._loading or st is None:
            return
        st.delay_after_ms = v
        self._save()

    def _wait_changed(self, v: int) -> None:
        st = self._current_step()
        if self._loading or st is None:
            return
        st.wait_ms = v
        self._save()

    def _step_on_changed(self, on: bool) -> None:
        st = self._current_step()
        if self._loading or st is None:
            return
        st.enabled = on
        self._save()

    def _delete(self) -> None:
        if self.seq is None:
            return
        answer = QMessageBox.question(
            self,
            "Delete Sequence",
            f"Delete “{self.seq.name}” and its {len(self.seq.steps)} steps?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.service.commands.remove_sequence(self.seq.id)
        self.service.commands_changed()
        self.show_sequence(None)
        self.changed.emit()


def _seq_detail(seq: Sequence) -> str:
    """A short line under a sequence's name in the export list, and what search matches."""
    phrases = ", ".join(seq.phrases) or "no commands"
    n = len(seq.steps)
    return f"{phrases} · {n} step{'s' if n != 1 else ''}"


class SequencesTab(QWidget):
    show_action = Signal(str)  # open this action on the Commands page

    def __init__(self, service: VoiceService, bridge, parent=None) -> None:
        super().__init__(parent)
        self.service = service
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(label("Sequences", "title"))
        titles.addWidget(label(INTRO, "subtitle", wrap=True))
        head.addLayout(titles, 1)
        head.setSpacing(10)
        self.import_btn = QPushButton("Import")
        set_icon(self.import_btn, "import")
        self.import_btn.setToolTip(
            "Add sequences from a file someone shared with you, choosing which ones to bring in."
        )
        self.import_btn.clicked.connect(lambda: self.import_sequences())
        self.export_btn = QPushButton("Export")
        set_icon(self.export_btn, "export")
        self.export_btn.setToolTip(
            "Save any of your sequences to a file you can share with others."
        )
        # A lambda: clicked() passes a "checked" flag that mustn't land in `seqs`.
        self.export_btn.clicked.connect(lambda: self.export_sequences())
        self.new_btn = QPushButton("New Sequence")
        set_icon(self.new_btn, "plus")
        self.new_btn.setObjectName("primary")
        self.new_btn.clicked.connect(self.new_sequence)
        for b in (self.import_btn, self.export_btn, self.new_btn):
            head.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(head)

        from dudecmd.ui.widgets.dock import DockSplitter, SideDock, VerticalTab

        split = self.split = DockSplitter()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(4, 0, 4, 4)
        self.list = QTreeWidget()
        self.list.setObjectName("sequenceList")
        self.list.setHeaderLabels(["Name", "Sequence Commands", "Steps", "On"])
        style_tree(self.list)
        self.list.setRootIsDecorated(False)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.header().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.list.header().setStretchLastSection(True)
        for i, w in enumerate((200, 220, 60, 40)):
            self.list.setColumnWidth(i, w)
        self.list.currentItemChanged.connect(lambda *_: self._selected())
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        ll.addWidget(self.list, 1)
        self.empty = label(
            "You don't have any sequences yet. Click “+ New Sequence”, give it a "
            "command, and add the actions it should press.",
            "muted",
            wrap=True,
        )
        ll.addWidget(self.empty)
        ui = service.config["ui"]
        self.list_dock = SideDock(left, "Your Sequences", "left")
        self.list_dock.toggled.connect(lambda on: ui.__setitem__("sequence_list_hidden", not on))
        split.add_dock(self.list_dock, 480)
        self.editor = SequenceEditor(service)
        self.editor.reserve_full_width()  # picking something won't widen it
        self.editor.changed.connect(self.refresh)
        self.editor.show_action.connect(self.show_action)
        self.dock = SideDock(self.editor, "Sequence Editor", "right")
        self.dock.toggled.connect(lambda on: ui.__setitem__("sequence_editor_hidden", not on))
        split.add_dock(self.dock, 620)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        if ui.get("sequence_editor_hidden"):
            self.dock.set_shown(False)
        elif ui.get("sequence_list_hidden"):
            self.list_dock.set_shown(False)
        strip = VerticalTab.WIDTH
        split.setSizes([480 if self.list_dock.shown else strip, 620 if self.dock.shown else strip])
        lay.addWidget(split, 1)
        bridge.index.connect(lambda _i: self.reload())
        self.reload()

    def reload(self) -> None:
        """New command set or new binds."""
        self.refresh()
        self._selected()

    def after_undo(self, before, after) -> None:
        """Undo or Redo changed the sequences: show the one that changed, on the same step."""
        old = {s.id: s for s in before.sequences}
        cur = self.editor.seq.id if self.editor.seq else None
        row = self.editor.steps.currentRow()
        edited = [s.id for s in after.sequences if old.get(s.id) != s]
        commands = self.service.commands
        pick = cur if cur in edited or not edited else edited[0]
        seq = commands.sequence(pick) if pick else None
        self.editor.show_sequence(seq)
        if seq is not None and pick == cur and seq.steps:
            self.editor._fill_steps(min(max(row, 0), len(seq.steps) - 1))
        self.refresh()
        if seq is not None:
            self._select(seq.id)

    def refresh(self) -> None:
        cur = self.editor.seq.id if self.editor.seq else None
        self.list.blockSignals(True)
        self.list.clear()
        pick = None
        for s in self.service.commands.sequences:
            it = QTreeWidgetItem(
                [s.name, ", ".join(s.phrases) or "—", str(len(s.steps)), "✓" if s.enabled else ""]
            )
            it.setData(0, ROLE, s.id)
            if not s.enabled:
                for c in range(4):
                    it.setForeground(c, QBrush(QColor(PALETTE["muted"])))
            self.list.addTopLevelItem(it)
            if s.id == cur:
                pick = it
        self.list.blockSignals(False)
        self.empty.setVisible(self.list.topLevelItemCount() == 0)
        if pick is not None:
            self.list.setCurrentItem(pick)
        elif cur is not None and self.service.commands.sequence(cur) is None:
            self.editor.show_sequence(None)

    def _selected(self) -> None:
        it = self.list.currentItem()
        seq = self.service.commands.sequence(it.data(0, ROLE)) if it else None
        if seq is not self.editor.seq:
            self.editor.show_sequence(seq)

    def new_sequence(self) -> None:
        self.dock.set_shown(True)
        seq = self.service.commands.add_sequence("New Sequence")
        self.service.commands_changed()
        self.refresh()
        for i in range(self.list.topLevelItemCount()):
            if self.list.topLevelItem(i).data(0, ROLE) == seq.id:
                self.list.setCurrentItem(self.list.topLevelItem(i))
        self.editor.name.setFocus()
        self.editor.name.selectAll()

    # -- sharing --
    def _selected_sequences(self) -> list[Sequence]:
        ids = [it.data(0, ROLE) for it in self.list.selectedItems()]
        seqs = [self.service.commands.sequence(i) for i in ids]
        return [s for s in seqs if s is not None]

    def export_sequences(self, seqs: list[Sequence] | None = None) -> None:
        """Export `seqs`, or let the player pick from all of them (the selected ones ticked)."""
        import json

        from PySide6.QtWidgets import QFileDialog

        from dudecmd.store.share import export_sequences
        from dudecmd.ui.sequence_chooser import SequenceChooser
        from dudecmd.ui.sets import sets_dir

        everything = list(self.service.commands.sequences)
        if not everything:
            QMessageBox.information(self, "Export Sequences", "There are no sequences to export.")
            return
        if seqs is None:
            picked = {s.id for s in self._selected_sequences()}
            dlg = SequenceChooser(
                self,
                "Export Sequences",
                "Tick the sequences to save to one file. Your friends can pick which of them "
                "to import.",
                [s.name for s in everything],
                "Export",
                checked={i for i, s in enumerate(everything) if s.id in picked} or None,
                details=[_seq_detail(s) for s in everything],
            )
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
            seqs = [everything[i] for i in dlg.chosen()]
        if not seqs:
            return
        name = seqs[0].name if len(seqs) == 1 else "Sequences"
        start = sets_dir() / f"{name}.sequences.json"
        path, _ = QFileDialog.getSaveFileName(self, "Export Sequences", str(start), SHARE_FILTER)
        if not path:
            return
        labels = {a.id: a.label for a in self.service.index.actions}
        data = export_sequences(seqs, labels)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1, ensure_ascii=False)
        except OSError as exc:
            QMessageBox.warning(self, "Export Sequences", f"Couldn't save the file: {exc}")
            return
        what = f"“{seqs[0].name}”" if len(seqs) == 1 else f"{len(seqs)} sequences"
        QMessageBox.information(
            self,
            "Export Sequences",
            f"Exported {what}. The file lists the game actions each step presses, not "
            "your keys, so it works with anyone's keybinds.",
        )

    def import_sequences(self) -> None:
        import json

        from PySide6.QtWidgets import QFileDialog

        from dudecmd.importer.model import STATUS_READY
        from dudecmd.store.share import (
            ShareError,
            import_sequences,
            sequence_details,
            sequence_names,
        )
        from dudecmd.ui.sequence_chooser import SequenceChooser
        from dudecmd.ui.sets import sets_dir

        path, _ = QFileDialog.getOpenFileName(
            self, "Import Sequences", str(sets_dir()), SHARE_FILTER
        )
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            names = sequence_names(data)
        except (OSError, ValueError, ShareError) as exc:
            QMessageBox.warning(self, "Import Sequences", f"Couldn't import that file. {exc}")
            return
        only = None
        if len(names) > 1:
            dlg = SequenceChooser(
                self,
                "Import Sequences",
                "This file has more than one sequence, so tick the ones you want. You can "
                "always delete any you don't end up needing.",
                names,
                "Import",
                details=sequence_details(data),
            )
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
            only = set(dlg.chosen())
        try:
            fillers = tuple(self.service.config["recognition"]["fillers"])
            result = import_sequences(data, self.service.commands, fillers, only)
        except ShareError as exc:
            QMessageBox.warning(self, "Import Sequences", f"Couldn't import that file. {exc}")
            return
        self.service.commands_changed()
        self.refresh()
        self._select(result.added[0].id)
        need = []
        for aid in result.action_ids():
            a = self.service.action(aid)
            if a is None or a.status != STATUS_READY:
                need.append((aid, a.label if a else result.action_names.get(aid, aid)))
        lines = [f"Added {len(result.added)} sequence(s)."]
        if result.dropped_phrases:
            lines.append(
                "These commands were left off because something else already uses them: "
                + ", ".join(f"“{p}” ({n})" for n, p in result.dropped_phrases)
                + "."
            )
        box = QMessageBox(self)
        box.setWindowTitle("Import Sequences")
        goto = None
        if need:
            lines.append(
                "These actions need a keyboard or mouse bind in Star Citizen before their "
                "steps can run:\n\n" + "\n".join(f"•  {label_}" for _, label_ in need[:12])
            )
            lines.append("Bind them in the game, then press Refresh Binds.")
            goto = box.addButton("Show in Commands", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Ok)
        box.setText("\n\n".join(lines))
        box.exec()
        if goto is not None and box.clickedButton() is goto:
            self.show_action.emit(need[0][0])

    # -- right-click menu --
    def _menu(self, pos) -> None:
        from PySide6.QtWidgets import QMenu

        it = self.list.itemAt(pos)
        if it is None:
            return
        if not it.isSelected():
            self.list.setCurrentItem(it)
        seqs = self._selected_sequences()
        if not seqs:
            return
        many = len(seqs) > 1
        menu = QMenu(self)
        if any(not s.enabled for s in seqs):
            menu.addAction(
                "Enable Sequences" if many else "Enable", lambda: self.set_enabled(seqs, True)
            )
        if any(s.enabled for s in seqs):
            menu.addAction(
                "Disable Sequences" if many else "Disable", lambda: self.set_enabled(seqs, False)
            )
        if not many:
            menu.addAction("Duplicate", lambda: self.duplicate(seqs[0]))
        menu.addAction("Export", lambda: self.export_sequences(seqs))
        menu.addSeparator()
        menu.addAction(
            f"Delete {len(seqs)} Sequences" if many else "Delete", lambda: self.delete(seqs)
        )
        menu.exec(self.list.viewport().mapToGlobal(pos))

    def set_enabled(self, seqs: list[Sequence], on: bool) -> None:
        for s in seqs:
            s.enabled = on
        self.service.commands_changed()
        if self.editor.seq in seqs:
            self.editor.show_sequence(self.editor.seq)
        self.refresh()

    def duplicate(self, seq: Sequence) -> None:
        names = {s.name.lower() for s in self.service.commands.sequences}
        name, n = f"{seq.name} (Copy)", 2
        while name.lower() in names:
            name = f"{seq.name} (Copy {n})"
            n += 1
        new = self.service.commands.add_sequence(name)
        new.steps = copy.deepcopy(seq.steps)
        new.reply = seq.reply
        new.enabled = seq.enabled
        # Phrases stay with the original: two sequences can't share one.
        self.service.commands_changed()
        self.refresh()
        self._select(new.id)

    def delete(self, seqs: list[Sequence], ask: bool = True) -> None:
        if ask:
            what = f"“{seqs[0].name}”" if len(seqs) == 1 else f"these {len(seqs)} sequences"
            answer = QMessageBox.question(self, "Delete Sequence", f"Delete {what}?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        for s in seqs:
            self.service.commands.remove_sequence(s.id)
        self.service.commands_changed()
        if self.editor.seq in seqs:
            self.editor.show_sequence(None)
        self.refresh()

    def _select(self, seq_id: str) -> None:
        for i in range(self.list.topLevelItemCount()):
            it = self.list.topLevelItem(i)
            if it.data(0, ROLE) == seq_id:
                self.list.setCurrentItem(it)
                return
