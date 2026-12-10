"""Keybind Builder (spec Epic B, B1): a guided flow that builds keyboard and mouse keybinds
from the game's defaults, improves the ones you have, or adds a set for voice and the Macro
Pad. One question per page; only the review page writes anything."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dudecmd.binds import builder as B
from dudecmd.binds.combo import Combo, layer_label
from dudecmd.binds.session import BindSession
from dudecmd.binds.situations import Situation, Situations
from dudecmd.ui.widgets.builder import (
    BuilderPage,
    BuilderShell,
    ChoiceCard,
    card_group,
    scroll_body,
    tag,
)
from dudecmd.ui.widgets.common import label

GOALS = (
    (
        B.FRESH,
        "Start Fresh from the Game's Defaults",
        "Go through what matters most with the game's own keys, and fix anything you "
        "changed by accident.",
    ),
    (
        B.IMPROVE,
        "Improve My Keybinds",
        "Keep what you have. Fill the gaps in what matters most, then the rest.",
    ),
    (
        B.VOICE_SET,
        "Add a Set for Voice and the Macro Pad",
        "Give every unbound action a combo nobody presses by accident, so voice commands "
        "and the Macro Pad can press it for you.",
    ),
    (
        B.GROUP,
        "Bind a Whole Group",
        "Emotes and the like: every one gets a combo on the same modifier keys, ready for "
        "voice commands and the Macro Pad.",
    ),
)

SETUPS = (
    (B.KBM, "Keyboard & Mouse", "A keyboard and a mouse, nothing else."),
    ("hotas", "HOTAS", "A stick and a throttle (hands on throttle and stick)."),
    ("hosas", "HOSAS", "Two sticks, one in each hand."),
    ("hosam", "HOSAM", "A stick in one hand and the mouse in the other."),
    ("hotam", "HOTAM", "A throttle in one hand and the mouse in the other."),
    ("gamepad", "Gamepad", "A controller, like an Xbox pad."),
)
LATER = "Sticks and gamepads come in a later update. Keyboard & Mouse works today."

CHOICE_TEXT = (
    (B.TOGGLE, "One Button", "One key switches it."),
    (B.SEPARATE, "On and Off", "Separate keys, so you always know which it does."),
    (B.BOTH, "Both", "One key for your hands, and separate ones for voice and the Macro Pad."),
)
REST_TEXT = (
    (B.SUGGEST_REST, "Suggest the Rest", "Free combos for voice and the Macro Pad."),
    (B.LEAVE, "Leave Them", "Only change what you picked."),
)
HOW_TEXT = {
    B.KEEP: "No change",
    B.DEFAULT: "Game default",
    B.SUGGESTED: "Suggested",
    B.OWN: "Your key",
}


def _cards(page: BuilderPage, options, picked, on_pick, cols: int = 1) -> dict[str, ChoiceCard]:
    grid = QGridLayout()
    grid.setSpacing(8)
    group = card_group(page)
    cards = {}
    for i, (key, title, text) in enumerate(options):
        c = ChoiceCard(title, text)
        group.addButton(c)
        c.setChecked(key == picked)
        c.toggled.connect(lambda on, k=key: on and on_pick(k))
        grid.addWidget(c, i // cols, i % cols)
        cards[key] = c
    for col in range(cols):
        grid.setColumnStretch(col, 1)
    page.body.addLayout(grid)
    return cards


# -- 1. what are you building --
class GoalPage(BuilderPage):
    def __init__(self, wiz: KeybindBuilder) -> None:
        super().__init__(
            "What Are You Building?",
            "Nothing changes until the last page, where you see every change first.",
        )
        self.wiz = wiz
        _cards(self, GOALS, wiz.answers.goal, self._pick)
        self.body.addStretch(1)

    def _pick(self, goal: str) -> None:
        self.wiz.answers.goal = goal
        self.wiz._rebuild()  # so the step count is right before Next
        self.changed.emit()

    def complete(self) -> bool:
        return self.wiz.answers.goal is not None


# -- 2. your setup --
class SetupPage(BuilderPage):
    def __init__(self, wiz: KeybindBuilder) -> None:
        super().__init__("Your Setup", "What do you play with?")
        self.wiz = wiz
        cards = _cards(self, SETUPS, wiz.answers.setup, self._pick, cols=2)
        for key, card in cards.items():
            card.setEnabled(key == B.KBM)
            if key != B.KBM:
                card.setToolTip(LATER)
        self.body.addWidget(label(LATER, "muted", wrap=True))
        self.body.addStretch(1)

    def _pick(self, setup: str) -> None:
        self.wiz.answers.setup = setup
        self.changed.emit()

    def complete(self) -> bool:
        return self.wiz.answers.setup == B.KBM


# -- 3. where you'll use it --
class SituationsPage(BuilderPage):
    def __init__(self, wiz: KeybindBuilder) -> None:
        super().__init__(
            "Where You'll Use It",
            "Pick every part of the game you want keybinds for. Movement comes first in each one.",
        )
        self.wiz = wiz
        grid = QGridLayout()
        grid.setSpacing(8)
        group = card_group(self, exclusive=False)
        sits = [s for s in wiz.data.situations if s.essentials]
        for i, s in enumerate(sits):
            c = ChoiceCard(s.name, s.about)
            group.addButton(c)
            c.setChecked(s.id in wiz.answers.situations)
            c.toggled.connect(lambda on, sid=s.id: self._pick(sid, on))
            grid.addWidget(c, i // 2, i % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.body.addLayout(grid)
        self.body.addStretch(1)

    def _pick(self, sid: str, on: bool) -> None:
        chosen = self.wiz.answers.situations
        if on and sid not in chosen:
            chosen.append(sid)
        elif not on and sid in chosen:
            chosen.remove(sid)
        order = [s.id for s in self.wiz.data.situations]
        chosen.sort(key=order.index)
        self.changed.emit()

    def complete(self) -> bool:
        return bool(self.wiz.answers.situations)


# -- 4. essentials, one page per situation --
class EssentialsPage(BuilderPage):
    def __init__(self, wiz: KeybindBuilder, sit: Situation) -> None:
        keep = wiz.answers.goal == B.FRESH
        super().__init__(
            f"{sit.name}: What Matters Most",
            (
                "The game's own keys come first. Change any you'd like to."
                if keep
                else "Your keys come first. Anything without one gets a free key."
            ),
        )
        self.wiz = wiz
        self.sit = sit
        self.rows = scroll_body(self)
        self.items: list[B.Essential] = []
        self.chips: dict[str, tuple] = {}

    def entering(self) -> None:
        if self.items:
            return
        self.items = B.essentials(self.wiz.session, self.sit)
        for e in self.items:
            self.rows.addWidget(self._row(e))
        self.rows.addStretch(1)

    def _row(self, e: B.Essential) -> QFrame:
        box = QFrame()
        box.setObjectName("builderRow")
        h = QHBoxLayout(box)
        h.setContentsMargins(12, 7, 8, 7)
        h.setSpacing(10)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label(e.action.label, "cardTitle"))
        was = []
        if e.now and not e.same_as_default:
            was.append(f"Game default: {e.default or 'none'}")
        if not e.can_change:
            was.append("Mouse buttons stay as they are")
        sub = tag(" · ".join(was))
        sub.setVisible(bool(was))
        names.addWidget(sub)
        h.addLayout(names, 1)
        why = tag("")
        h.addWidget(why)
        chip = tag("", "keyChip")
        h.addWidget(chip)
        change = QPushButton("Change")
        change.setEnabled(e.can_change)
        change.setAccessibleName(f"Change {e.action.label}")
        change.clicked.connect(lambda _=False, e=e, b=change: self._menu(e, b))
        h.addWidget(change)
        self.chips[e.action.id] = (chip, why)
        self._show(e)
        return box

    def _how(self, e: B.Essential) -> tuple[str, Combo | None]:
        how, combo = self.wiz.answers.pick(e.action.id)
        return (how or B.first_pick(self.wiz.answers.goal, e)), combo

    def _show(self, e: B.Essential) -> None:
        chip, why = self.chips[e.action.id]
        how, combo = self._how(e)
        text = {
            B.KEEP: e.now,
            B.DEFAULT: e.default,
            B.SUGGESTED: (combo or e.suggested).label() if (combo or e.suggested) else "",
            B.OWN: combo.label() if combo else "",
        }[how]
        chip.setText(text or "Not bound")
        chip.setProperty("none", not text)
        chip.style().unpolish(chip)
        chip.style().polish(chip)
        # Only say where a key comes from when it's not the one you have now.
        why.setText(HOW_TEXT[how] if how != B.KEEP and text != e.now else "")
        problem = self.wiz.problems.get(e.action.id)
        chip.setToolTip(problem or "")

    def _menu(self, e: B.Essential, button: QPushButton) -> None:
        m = QMenu(self)
        if e.now:
            m.addAction(f"Keep {e.now}", lambda: self._set(e, B.KEEP))
        if e.default and not e.same_as_default:
            m.addAction(f"Use the Game Default ({e.default})", lambda: self._set(e, B.DEFAULT))
        if e.suggested is not None:
            m.addAction(f"Use Suggested ({e.suggested.label()})", lambda: self._set(e, B.SUGGESTED))
        m.addAction("Press Your Own", lambda: self._own(e))
        m.exec(button.mapToGlobal(button.rect().bottomLeft()))

    def _set(self, e: B.Essential, how: str, combo: Combo | None = None) -> None:
        self.wiz.answers.set_pick(e.action.id, how, combo)
        self._show(e)
        self.changed.emit()

    def _own(self, e: B.Essential) -> None:
        from dudecmd.ui.widgets.triggers import TriggerDialog

        dlg = TriggerDialog(
            self,
            title="Press Your Own",
            what=f"Press the key you want for {e.action.label}, with any modifiers.",
            keys_only=True,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.result_text:
            return
        if dlg.result_text.startswith("mouse"):
            self.wiz.say("Pick a keyboard key. Mouse buttons can be bound in the game.")
            return
        combo = Combo.parse(dlg.result_text)
        problem = self.wiz.session.problem(combo, e.action)
        if problem:
            self.wiz.say(f"{combo.label()}: {problem}. It's still picked; check it on the review.")
        self._set(e, B.OWN, combo)


# -- 5. one button or two --
class ChoicesPage(BuilderPage):
    def __init__(self, wiz: KeybindBuilder, choices) -> None:
        super().__init__(
            "One Button or Two?",
            "The game lets some things switch with one key, or turn on and off with "
            "separate keys. Separate keys suit voice: “gear down” never raises it.",
        )
        self.wiz = wiz
        rows = scroll_body(self)
        for c in choices:
            rows.addWidget(self._row(c))
        rows.addStretch(1)

    def _row(self, c) -> QFrame:
        from dudecmd.ui.suggest_dialog import _segments

        box = QFrame()
        box.setObjectName("builderRow")
        v = QVBoxLayout(box)
        v.setContentsMargins(12, 8, 12, 10)
        v.setSpacing(6)
        v.addWidget(label(c.name, "cardTitle"))
        seg, group, buttons = _segments(
            [
                (k, t if k != B.SEPARATE else f"{c.on_word} and {c.off_word}", tip)
                for k, t, tip in CHOICE_TEXT
            ],
            lambda k, c=c: self._pick(c, k),
        )
        box._group = group  # keep the group alive with the row
        v.addLayout(seg)
        buttons[self.wiz.answers.choices.get(c.toggle, B.TOGGLE)].setChecked(True)
        return box

    def _pick(self, c, k: str) -> None:
        self.wiz.answers.choices[c.toggle] = k
        self.changed.emit()


# -- 6. everything else --
class RestPage(BuilderPage):
    optional = True

    def __init__(self, wiz: KeybindBuilder) -> None:
        super().__init__(
            "Everything Else",
            "What about the rest of each part of the game, the actions with no key?",
        )
        self.wiz = wiz
        self.rows = scroll_body(self)
        self.built = False

    def entering(self) -> None:
        if self.built:
            return
        self.built = True
        from dudecmd.ui.suggest_dialog import _segments

        taken = set()
        for sid in self.wiz.answers.situations:
            sit = self.wiz.data.get(sid)
            n = len(B.rest_actions(self.wiz.session, sit, taken))
            box = QFrame()
            box.setObjectName("builderRow")
            v = QVBoxLayout(box)
            v.setContentsMargins(12, 8, 12, 10)
            v.setSpacing(6)
            head = QHBoxLayout()
            head.addWidget(label(sit.name, "cardTitle"), 1)
            head.addWidget(tag(f"{n} without a key" if n else "Every action has a key"))
            v.addLayout(head)
            seg, group, buttons = _segments(REST_TEXT, lambda k, sid=sid: self._pick(sid, k))
            box._group = group
            v.addLayout(seg)
            for b in buttons.values():
                b.setEnabled(n > 0)
            buttons[self.wiz.answers.rest.get(sid, B.LEAVE)].setChecked(True)
            self.rows.addWidget(box)
        self.rows.addStretch(1)

    def _pick(self, sid: str, k: str) -> None:
        self.wiz.answers.rest[sid] = k
        self.changed.emit()


# -- a whole group (B2) --
class GroupPage(BuilderPage):
    def __init__(self, wiz: KeybindBuilder) -> None:
        super().__init__("Which Group?", "Every action in it with no key gets one.")
        self.wiz = wiz
        options = []
        for g in wiz.data.groups:
            n = len(B.group_actions(wiz.session, wiz.data, g.id))
            text = f"{g.about} {n} without a key." if n else f"{g.about} All have a key."
            options.append((g.id, g.name, text))
        cards = _cards(self, options, wiz.answers.group, self._pick)
        for gid, card in cards.items():
            card.setEnabled(bool(B.group_actions(wiz.session, wiz.data, gid)))
        self.body.addStretch(1)

    def _pick(self, gid: str) -> None:
        if self.wiz.answers.group != gid:
            self.wiz.answers.layer = None
        self.wiz.answers.group = gid
        self.changed.emit()

    def complete(self) -> bool:
        return bool(B.group_actions(self.wiz.session, self.wiz.data, self.wiz.answers.group))


class LayerPage(BuilderPage):
    def __init__(self, wiz: KeybindBuilder) -> None:
        super().__init__(
            "Which Modifier Keys?",
            "The whole group goes on one set of modifier keys you'd never hold by hand. "
            "Voice commands and the Macro Pad do the holding.",
        )
        self.wiz = wiz
        self.box = QVBoxLayout()
        self.body.addLayout(self.box)
        self.body.addStretch(1)
        self.built_for = None

    def entering(self) -> None:
        a = self.wiz.answers
        if self.built_for == a.group:
            return
        self.built_for = a.group
        while self.box.count():
            it = self.box.takeAt(0)
            if it.layout():
                while it.layout().count():
                    w = it.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
        actions = B.group_actions(self.wiz.session, self.wiz.data, a.group)
        layers = B.layers_for(self.wiz.session, actions)
        if a.layer not in {x.text for x in layers}:
            a.layer = layers[0].text if layers else None
        options = []
        for x in layers:
            mine = (
                "None of your keybinds use them."
                if not x.used
                else f"{x.used} of your keybinds use them."
            )
            options.append((x.text, layer_label(x.modifiers), f"Room for {x.free}. {mine}"))
        grid = QGridLayout()
        grid.setSpacing(8)
        group = card_group(self)
        for i, (key, title, text) in enumerate(options):
            c = ChoiceCard(title, text)
            group.addButton(c)
            c.setChecked(key == a.layer)
            c.toggled.connect(lambda on, k=key: on and self._pick(k))
            grid.addWidget(c, i, 0)
        self.box.addLayout(grid)
        self.changed.emit()

    def _pick(self, layer: str) -> None:
        self.wiz.answers.layer = layer
        self.changed.emit()

    def complete(self) -> bool:
        return bool(self.wiz.answers.layer)


# -- 7. review --
class ReviewPage(BuilderPage):
    apply_text = "Apply"

    def __init__(self, wiz: KeybindBuilder) -> None:
        super().__init__("Review", "")
        self.wiz = wiz
        self.rows = scroll_body(self)
        self.planned: list[B.Planned] = []

    def entering(self) -> None:
        from PySide6.QtGui import QGuiApplication

        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.planned = B.plan(self.wiz.session, self.wiz.data, self.wiz.answers)
            self.wiz.problems = B.check(self.wiz.session, self.planned)
        finally:
            QGuiApplication.restoreOverrideCursor()
        while self.rows.count():
            it = self.rows.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        n = len(self.planned)
        bad = len(self.wiz.problems)
        self.subtitle = (
            "Nothing to change. Go back and pick something, or close."
            if not n
            else f"{n} keybind{'s' if n != 1 else ''} to change."
            + (f" {bad} need{'s' if bad == 1 else ''} another key first." if bad else "")
        )
        self.wiz.sub.setText(self.subtitle)
        by_sit: dict[str, list[B.Planned]] = {}
        for p in self.planned:
            by_sit.setdefault(p.situation, []).append(p)
        for sit in self.wiz.data.situations:
            items = by_sit.get(sit.id)
            if not items:
                continue
            self.rows.addSpacing(4)
            self.rows.addWidget(label(f"{sit.name} ({len(items)})", "section"))
            for p in items:
                self.rows.addWidget(self._row(p))
        self.rows.addStretch(1)
        self.changed.emit()

    def _row(self, p: B.Planned) -> QWidget:
        w = QFrame()
        w.setObjectName("builderRow")
        h = QHBoxLayout(w)
        h.setContentsMargins(12, 6, 12, 6)
        h.setSpacing(10)
        h.addWidget(label(p.action.label), 1)
        h.addWidget(tag(p.why))
        if p.old:
            h.addWidget(tag(p.old, "keyChip"))
            h.addWidget(tag("→"))
        new = tag(p.new or "Not bound", "keyChip")
        h.addWidget(new)
        problem = self.wiz.problems.get(p.action.id)
        if problem:
            warn = label(f"⚠ {problem}", "warnText")
            warn.setToolTip("Go back and pick another key for it.")
            h.addWidget(warn)
        return w

    def complete(self) -> bool:
        return bool(self.planned) and not self.wiz.problems


class KeybindBuilder(BuilderShell):
    def __init__(self, session: BindSession, config: dict, *, game_running: bool = False,
                 parent=None) -> None:  # fmt: skip
        super().__init__("Keybind Builder", parent)
        self.session = session
        self.config = config
        self.data = Situations.load()
        self.answers = B.Answers.from_config(config)
        self.problems: dict[str, str] = {}
        self.game_running = game_running
        self.note = label("", "warnText", wrap=True)
        self.note.setVisible(False)
        self.layout().insertWidget(self.layout().count() - 1, self.note)
        self._goal = GoalPage(self)
        self._fixed = [self._goal]
        self._kept: dict[str, BuilderPage] = {}
        self._built_for = None
        self._rebuild()
        start = next((i for i, p in enumerate(self.pages) if _key(p) == self.answers.page), 0)
        # Reopening goes back to where you were, but never past a page that needs an answer.
        for i in range(start):
            if not self.pages[i].complete():
                start = i
                break
        self.go(start)

    def _rebuild(self) -> None:
        """The pages after Where You'll Use It depend on the answers so far."""
        a = self.answers
        key = (a.goal, tuple(a.situations))
        if key == self._built_for:
            return
        self._built_for = key
        pages: list[BuilderPage] = [self._goal]
        old = {_key(p): p for p in self.pages}
        if a.goal == B.GROUP:
            pages += [self._keep(GroupPage), self._keep(LayerPage), ReviewPage(self)]
            self.set_pages(pages)
            return
        pages += [self._keep(SetupPage), self._keep(SituationsPage)]
        sits = [self.data.get(s) for s in a.situations]
        if a.goal != B.VOICE_SET:
            for s in sits:
                pages.append(old.get(f"essentials:{s.id}") or EssentialsPage(self, s))
            choices = B.choices_for(self.data, a)
            if choices:
                pages.append(ChoicesPage(self, choices))
            pages.append(RestPage(self))
        pages.append(ReviewPage(self))
        self.set_pages(pages)

    def keeps(self, page: BuilderPage) -> bool:
        return page is self._goal or page in self._kept.values()

    def _keep(self, kind) -> BuilderPage:
        """Pages that only gather answers stay the same widget while the goal moves."""
        name = kind.__name__
        if name not in self._kept:
            self._kept[name] = kind(self)
        return self._kept[name]

    def leaving(self, page: BuilderPage) -> None:
        if page is self._goal or isinstance(page, SituationsPage | SetupPage):
            self._rebuild()

    def went(self, page: BuilderPage) -> None:
        self.say("")
        self.answers.page = _key(page)
        self.answers.to_config(self.config)

    def say(self, text: str) -> None:
        self.note.setText(text)
        self.note.setVisible(bool(text))

    def has_answers(self) -> bool:
        return not self.answers.empty()

    def planned(self) -> list[B.Planned]:
        page = self.pages[-1]
        return list(page.planned) if isinstance(page, ReviewPage) else []

    def changes(self):
        return [p.change() for p in self.planned()]

    def finish(self) -> None:
        self.answers.to_config(self.config)
        self.accept()


def _key(page: BuilderPage) -> str:
    if isinstance(page, EssentialsPage):
        return f"essentials:{page.sit.id}"
    return type(page).__name__


def build_keybinds(parent, service):
    """The whole flow: build, ask how to add them, apply. Returns Told, or None."""
    from PySide6.QtGui import QGuiApplication

    from dudecmd import system
    from dudecmd.binds.session import LAYOUT
    from dudecmd.binds.writer import WriteError
    from dudecmd.store.config import save_config
    from dudecmd.ui.suggest_dialog import HowDialog, Told, session_for, undo_for

    QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        session = session_for(service)
        running = system.game_running()
    finally:
        QGuiApplication.restoreOverrideCursor()
    if session is None:
        return Told("Pick your Star Citizen folder first, in Settings › General.")
    dlg = KeybindBuilder(session, service.config, game_running=running, parent=parent)
    ok = dlg.exec() == QDialog.DialogCode.Accepted
    save_config(service.config)  # answers are kept, so it reopens where it left off
    if not ok:
        return None
    changes = dlg.changes()
    if not changes:
        return None
    how = HowDialog(parent, default_name="Void Command Builder")
    if how.exec() != QDialog.DialogCode.Accepted or how.how() is None:
        return None
    n = len(changes)
    many = f"{n} keybind{'s' if n != 1 else ''}"
    try:
        out = session.apply(changes, how.how(), f"Keybind Builder: {many}",
                            layout_name=how.name.text(), game_running=running)  # fmt: skip
    except (WriteError, OSError) as exc:
        return Told(f"Couldn't change the keybinds. {exc}")
    B.clear(service.config)
    save_config(service.config)
    added = offer_voice_commands(parent, service, dlg.planned())
    undo = undo_for(service, session, out, changes)
    also = f" Added {added} voice command{'s' if added != 1 else ''}." if added else ""
    if out.how == LAYOUT:
        return Told(
            f"Saved {out.layout.name} with {many}. Load it in Star Citizen's keybinding "
            f"options.{also}"
        )
    if out.how == "queued":
        return Told(f"{many.capitalize()} change when Star Citizen closes.{also}", undo)
    return Told(f"Changed {many}.{also}", undo)


def offer_voice_commands(parent, service, planned: list[B.Planned]) -> int:
    """Step 10: offer a voice command for each new keybind that has none. Returns how
    many were added."""
    from dudecmd.ui.widgets.confirm import confirm

    cs = service.commands
    have = {c.action_id for c in cs.commands if c.phrases}
    fresh = [p for p in planned if p.combo is not None and p.action.id not in have]
    fillers = tuple(service.config.get("recognition", {}).get("fillers") or ())
    phrases = B.voice_phrases(fresh, cs.all_phrases(), fillers)
    if not phrases:
        return 0
    n = len(phrases)
    examples = " or ".join(f"“{s}”" for s in list(phrases.values())[:2])
    if not confirm(
        parent,
        "Add Voice Commands?",
        f"One for each new keybind, named after it: say {examples} to press it. "
        f"{n} command{'s' if n != 1 else ''}. You can change the phrases on the Commands page.",
        "Add Commands",
    ):
        return 0
    for aid, phrase in phrases.items():
        cmd = cs.add(aid)
        if phrase not in cmd.phrases:
            cmd.phrases.append(phrase)
    service.commands_changed()
    return n
