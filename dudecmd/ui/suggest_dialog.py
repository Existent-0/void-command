"""Suggest a Keybind (spec Epic A, A5): pick a free keyboard bind for an action, then pick
how to add it (Jakob's call: ask every time), change the keybinds or save a layout file."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from dudecmd.binds.combo import Combo
from dudecmd.binds.session import DIRECT, LAYOUT, BindSession
from dudecmd.binds.suggest import HANDS, VOICE, Suggestion
from dudecmd.importer.model import Action
from dudecmd.ui.widgets.common import FlowLayout, join_segments, label

PURPOSES = (
    (HANDS, "Hands", "You'll press it yourself, so it should be easy to reach."),
    (
        VOICE,
        "Voice & Macro Pad",
        "Only voice commands and the Macro Pad press it, so it can be a combo nobody "
        "presses by accident.",
    ),
)
HOW = {
    DIRECT: (
        "Change My Keybinds",
        "Void Command adds it to your keybinds and keeps a backup, so you can put them back.",
    ),
    LAYOUT: (
        "Save a Layout File",
        "Your keybinds stay as they are. You get a new layout with this keybind added, to "
        "load in Star Citizen's keybinding options.",
    ),
}


def _segments(options, on_pick) -> tuple[QHBoxLayout, QButtonGroup, dict]:
    lay = QHBoxLayout()
    lay.setSpacing(0)
    group = QButtonGroup()
    buttons = {}
    for i, (key, text, tip) in enumerate(options):
        b = QPushButton(text.replace("&", "&&"))  # a lone & would mark a shortcut key
        b.setObjectName("segment")
        b.setProperty("edge", "first" if i == 0 else "last")
        b.setCheckable(True)
        b.setMinimumHeight(30)  # segments have no height of their own
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.toggled.connect(lambda on, k=key: on and on_pick(k))
        group.addButton(b)
        lay.addWidget(b, 1)
        buttons[key] = b
    join_segments(group)
    return lay, group, buttons


class SuggestDialog(QDialog):
    """Suggestions for one action, or your own key, then Add Keybind."""

    def __init__(
        self, session: BindSession, action: Action, *, game_running: bool = False, parent=None
    ) -> None:
        super().__init__(parent)
        self.session = session
        self.action = session.action(action.id) or action
        self.partner = session.unbound_partner(self.action)
        self.purpose = HANDS
        self.picked: Combo | None = None
        self.partner_combo: Combo | None = None
        self.own: Combo | None = None
        self.setWindowTitle("Suggest a Keybind")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 14)
        lay.setSpacing(10)
        lay.addWidget(label("Suggest a Keybind", "title"))
        lay.addWidget(
            label(
                f"A free keyboard bind for {self.action.label}. Voice commands press it for "
                "you once it's added.",
                "subtitle",
                wrap=True,
            )
        )

        lay.addWidget(label("Who Presses It", "section"))
        seg, self._purpose_group, self.purpose_buttons = _segments(PURPOSES, self._set_purpose)
        lay.addLayout(seg)

        lay.addWidget(label("Suggestions", "section"))
        self.chips_box = QWidget()
        self.chips = FlowLayout(self.chips_box)
        self.chips.setContentsMargins(0, 0, 0, 0)
        self.chip_group = QButtonGroup(self)
        self.chip_group.setExclusive(True)
        lay.addWidget(self.chips_box)
        self.why = label("", "muted", wrap=True)
        lay.addWidget(self.why)
        self.pair_note = label("", "muted", wrap=True)
        lay.addWidget(self.pair_note)
        self.empty = label("No free keys fit. Choose another key yourself.", "muted", wrap=True)
        lay.addWidget(self.empty)

        own_row = QHBoxLayout()
        self.choose = QPushButton("Choose Another Key")
        self.choose.clicked.connect(self._choose_key)
        own_row.addWidget(self.choose)
        own_row.addStretch(1)
        lay.addLayout(own_row)
        self.warn = label("", "warnText", wrap=True)
        self.warn.setVisible(False)
        lay.addWidget(self.warn)

        if game_running:
            lay.addWidget(
                label(
                    "Star Citizen is running. If you change your keybinds, it's added when "
                    "the game closes.",
                    "muted",
                    wrap=True,
                )
            )

        buttons = QDialogButtonBox()
        self.ok = buttons.addButton("Add Keybind", QDialogButtonBox.ButtonRole.AcceptRole)
        self.ok.setObjectName("primary")
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addStretch(1)
        lay.addWidget(buttons)
        self.purpose_buttons[HANDS].setChecked(True)

    # -- suggestions --
    def _set_purpose(self, purpose: str) -> None:
        self.purpose = purpose
        self._fill()

    def _suggestions(self) -> list[tuple[Suggestion, Suggestion | None]]:
        if self.partner is not None:
            pairs = self.session.suggester.suggest_pair(
                self.action, self.partner, self.purpose, limit=5
            )
            if pairs:
                return list(pairs)
        return [(s, None) for s in self.session.suggest(self.action, self.purpose)]

    def _fill(self) -> None:
        for b in self.chip_group.buttons():
            self.chip_group.removeButton(b)
            b.hide()
            b.deleteLater()
        while self.chips.count():
            self.chips.takeAt(0)
        found = self._suggestions()
        if self.own is not None:
            found.insert(0, (Suggestion(self.own, None, 0, ("Your pick",)), None))
        for i, (s, other) in enumerate(found):
            text = s.combo.label() + (f"  /  {other.combo.label()}" if other else "")
            b = QPushButton(text)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setToolTip(" · ".join(s.reasons))
            b.toggled.connect(lambda on, s=s, o=other: on and self._pick(s, o))
            self.chip_group.addButton(b)
            self.chips.addWidget(b)
            if i == 0:
                b.setChecked(True)
        self.empty.setVisible(not found)
        if not found:
            self._pick(None, None)

    def _pick(self, s: Suggestion | None, other: Suggestion | None) -> None:
        self.picked = s.combo if s else None
        self.partner_combo = other.combo if other else None
        reasons = list(s.reasons) if s else []
        if other is not None and reasons:
            reasons = reasons[1:]  # "Next to ..." says what the pair note below says
        self.why.setText(" · ".join(reasons))
        self.why.setVisible(bool(self.why.text()))
        if self.partner is not None and other is not None:
            self.pair_note.setText(
                f"{self.partner.label} gets {other.combo.label()}, so the pair sits together."
            )
        else:
            self.pair_note.setText("")
        self.pair_note.setVisible(bool(self.pair_note.text()))
        problem = self.session.problem(self.picked, self.action) if self.picked else None
        self.warn.setText(f"⚠ {problem}" if problem else "")
        self.warn.setVisible(bool(problem))
        self.ok.setEnabled(self.picked is not None and not problem)

    def _choose_key(self) -> None:
        from dudecmd.ui.widgets.triggers import TriggerDialog

        dlg = TriggerDialog(
            self,
            title="Choose a Key",
            what="Press the key you want, with any modifiers.",
            keys_only=True,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.result_text:
            return
        text = dlg.result_text
        if text.startswith("mouse"):
            self.warn.setText("⚠ Pick a keyboard key. Mouse buttons can be bound in the game.")
            self.warn.setVisible(True)
            return
        self.own = Combo.parse(text)
        self._fill()  # puts it first and picks it

    # -- result --
    def changes(self):
        out = [self.session.change(self.action, self.picked)]
        if self.partner is not None and self.partner_combo is not None:
            out.append(self.session.change(self.partner, self.partner_combo))
        return out

    def summary(self) -> str:
        n = len(self.changes())
        return f"Added {n} keybind{'s' if n != 1 else ''}"


class HowDialog(QDialog):
    """Ask every time: change the keybinds, or save a layout file."""

    def __init__(self, parent=None, default_name: str = "Void Command") -> None:
        super().__init__(parent)
        self.setWindowTitle("Add Keybind")
        self.setMinimumWidth(480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 14)
        lay.setSpacing(10)
        lay.addWidget(label("How Do You Want to Add It?", "title"))
        self.group = QButtonGroup(self)
        self.buttons: dict[str, QRadioButton] = {}
        for key, (title, text) in HOW.items():
            box = QFrame()
            box.setObjectName("panel")
            bl = QVBoxLayout(box)
            rb = QRadioButton(title)
            rb.setStyleSheet("font-weight: 600;")
            rb.toggled.connect(self._update)
            self.group.addButton(rb)
            self.buttons[key] = rb
            bl.addWidget(rb)
            bl.addWidget(label(text, "muted", wrap=True))
            if key == LAYOUT:
                self.name = QLineEdit(default_name)
                self.name.setPlaceholderText("Layout name")
                self.name.textChanged.connect(self._update)
                bl.addWidget(self.name)
            lay.addWidget(box)
        buttons = QDialogButtonBox()
        self.ok = buttons.addButton("Add", QDialogButtonBox.ButtonRole.AcceptRole)
        self.ok.setObjectName("primary")
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addStretch(1)
        lay.addWidget(buttons)
        self._update()

    def how(self) -> str | None:
        return next((k for k, b in self.buttons.items() if b.isChecked()), None)

    def _update(self, *_args) -> None:
        how = self.how()
        self.name.setEnabled(how == LAYOUT)
        self.ok.setEnabled(how is not None and (how != LAYOUT or bool(self.name.text().strip())))


def session_for(service) -> BindSession | None:
    """The bind session for the current import, built once (it reads the game data)."""
    from pathlib import Path

    channel = service.config.get("active_channel")
    if not channel:
        return None
    cached = getattr(service, "_bind_session", None)
    if cached is not None and cached[0] is service.index:
        return cached[1]
    session = BindSession.build(Path(channel), service.config)
    service._bind_session = (service.index, session)
    return session


def suggest_keybind(parent, service, action: Action) -> str | None:
    """The whole flow for one action. Returns what to tell the player, or None if they
    canceled."""
    from PySide6.QtGui import QGuiApplication

    from dudecmd import system
    from dudecmd.binds.writer import WriteError

    QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        session = session_for(service)
        running = system.game_running()
    finally:
        QGuiApplication.restoreOverrideCursor()
    if session is None:
        return "Pick your Star Citizen folder first, in Settings › General."
    dlg = SuggestDialog(session, action, game_running=running, parent=parent)
    if dlg.exec() != QDialog.DialogCode.Accepted or dlg.picked is None:
        return None
    how = HowDialog(parent)
    if how.exec() != QDialog.DialogCode.Accepted or how.how() is None:
        return None
    changes = dlg.changes()
    keys = ", ".join(c.combo.label() for c in changes if c.combo)
    try:
        out = session.apply(changes, how.how(), dlg.summary(), layout_name=how.name.text(),
                            game_running=running)  # fmt: skip
    except (WriteError, OSError) as exc:
        return f"Couldn't add the keybind. {exc}"
    if out.how == LAYOUT:
        return f"Saved {out.layout.name} with {keys}. Load it in Star Citizen's keybinding options."
    if out.how == "queued":
        from dudecmd.store.config import save_config

        save_config(service.config)  # it waits in the settings until the game closes
        return f"{keys} is added when Star Citizen closes."
    return f"Keybind added: {keys}."


def apply_waiting(service) -> str | None:
    """Keybinds that waited for Star Citizen to close: add them once it has, and the file
    has been quiet a moment. Returns what to tell the player, if anything happened."""
    if not service.config.get("pending_binds"):
        return None
    from dudecmd import system
    from dudecmd.binds.queue import PendingQueue
    from dudecmd.binds.writer import WriteError
    from dudecmd.store.config import save_config

    if system.game_running():
        return None
    session = session_for(service)
    if session is None:
        return None
    try:
        result = session.apply_pending(game_running=False)
    except (WriteError, OSError) as exc:
        PendingQueue().to_config(service.config)  # don't try the same broken change forever
        save_config(service.config)
        return f"Couldn't add the keybinds that were waiting. {exc}"
    if result is None:
        return None
    save_config(service.config)
    n = result.changed
    return f"{n} keybind{'s' if n != 1 else ''} added now that Star Citizen has closed."
