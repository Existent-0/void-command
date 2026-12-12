"""The Contract Board and the contract strip (spec 7.5, 7.6, D6 and D7). Overlay only (Q9).

The board is an overlay you can click (PanelOverlay): opened by its hotkey, "show
contracts", or Overlay Focus. Three views: By Stop ("what do I do where?"), By Contract,
By Cargo. Cross off a leg with its box, drag a stop by its grip (or use its menu), fill in
a field that isn't sure (a "~" guess or a "?"), hide or remove a contract.

The strip is passive and click-through: the next stop, or how many contracts. Off unless
the player turns it on.
"""

from __future__ import annotations

from html import escape

from PySide6.QtCore import QEvent, QRect, Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from dudecmd.contracts.board import (
    by_cargo,
    by_stop,
    move_stop,
    one_place,
    summary,
)
from dudecmd.contracts.gamedata import GameData
from dudecmd.contracts.model import ContractStore
from dudecmd.ui.overlays.panel import GRIP, PanelOverlay
from dudecmd.ui.widgets.common import PALETTE, join_segments, label

VIEWS = (("stop", "By Stop"), ("contract", "By Contract"), ("cargo", "By Cargo"))
WHAT = {"pickup": "Pick up", "dropoff": "Drop off"}


def _muted(text: str) -> str:
    return f'<span style="color:{PALETTE["muted"]}">{escape(text)}</span>'


def _field(value, sure: str, link: str) -> str:
    """A field as it should read: sure plainly, a guess muted with "~", unknown as "?"
    to fill in. Nothing unsure looks sure."""
    if sure == "unknown" or value in (None, ""):
        return f'<a href="{link}" style="color:{PALETTE["accent_light"]}">?</a>'
    text = escape(str(value))
    if sure == "guess":
        return f'<a href="{link}" style="color:{PALETTE["muted"]}">~{text}</a>'
    return text


def contracts_cfg(config: dict) -> dict:
    return config.setdefault("contracts", {})


class ContractBoard(PanelOverlay):
    changed = Signal()  # the player changed something; the strip may need redrawing

    MIN_W, MIN_H = 380, 200
    DEFAULT = QRect(80, 120, 480, 420)

    def __init__(self, service, store: ContractStore, game=None, parent=None) -> None:
        super().__init__(service, "contracts", "Contract Board", parent)
        self.store = store
        self.game = game or (lambda: GameData.empty())  # called when a list is needed
        self.view = str(self.cfg.get("view") or "stop")
        self._moving: tuple[str, int] | None = None  # (place, start y) while dragging
        self.setAccessibleName("Contract Board")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(GRIP, GRIP, GRIP, GRIP)
        lay.setSpacing(4)
        self.bar = QFrame()
        self.bar.setObjectName("noteBar")
        bl = QHBoxLayout(self.bar)
        bl.setContentsMargins(6, 2, 2, 2)
        bl.setSpacing(2)
        title = QLabel("Contract Board")
        title.setObjectName("noteTitle")
        title.setCursor(Qt.CursorShape.SizeAllCursor)
        bl.addWidget(title, 1)
        self.views = QButtonGroup(self)
        self.view_buttons: dict[str, QPushButton] = {}
        for i, (key, text) in enumerate(VIEWS):
            b = QPushButton(text)
            b.setObjectName("segment")
            b.setProperty(
                "edge", "first" if i == 0 else "last" if i == len(VIEWS) - 1 else "middle"
            )
            b.setCheckable(True)
            b.setChecked(key == self.view)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            b.clicked.connect(lambda _=False, k=key: self.set_view(k))
            self.views.addButton(b)
            self.view_buttons[key] = b
            bl.addWidget(b)
        join_segments(self.views)
        bl.addSpacing(6)
        close = QPushButton("✕")
        close.setObjectName("noteTool")
        close.setFixedSize(28, 26)
        close.setToolTip("Close (Esc)")
        close.setAccessibleName("Close the Contract Board")
        close.clicked.connect(self.stop_editing)
        bl.addWidget(close)
        lay.addWidget(self.bar)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("boardScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.viewport().setAutoFillBackground(False)
        lay.addWidget(self.scroll, 1)
        self.footer = QLabel()
        self.footer.setObjectName("muted")
        self.footer.setTextFormat(Qt.TextFormat.RichText)
        self.footer.linkActivated.connect(self._footer_link)
        lay.addWidget(self.footer)

        self.drag_by(self.bar, title)
        self._set_interactive(False)
        self.setGeometry(self.saved_geometry())
        self.refresh()

    # -- the panel's side --
    @property
    def cfg(self) -> dict:
        return contracts_cfg(self.service.config).setdefault("board", {})

    @property
    def status(self) -> str:
        return "idle"  # closed, the board is hidden; Hide All brings nothing back

    def opened(self) -> None:
        self.refresh()
        self.view_buttons[self.view].setFocus()

    def closing(self) -> None:
        self._save()

    def geometry_kept(self) -> None:
        self._save_config()

    # -- contents --
    def set_view(self, view: str) -> None:
        self.view = view
        self.cfg["view"] = view
        self.view_buttons[view].setChecked(True)
        self._save_config()
        self.refresh()
        self._active()

    def refresh(self) -> None:
        body = QWidget()
        body.setObjectName("boardBody")
        v = QVBoxLayout(body)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(8)
        contracts = self.store.board()
        if not contracts:
            v.addWidget(self._empty())
        elif self.view == "contract":
            for c in contracts:
                v.addWidget(self._contract_row(c))
        elif self.view == "cargo":
            for line in by_cargo(contracts):
                v.addWidget(self._cargo_row(line))
        else:
            self._stops = by_stop(contracts, self.store.stop_order)
            self._stop_rows = []
            for stop in self._stops:
                row = self._stop_row(stop)
                self._stop_rows.append((stop.place, row))
                v.addWidget(row)
        v.addStretch(1)
        self.scroll.setWidget(body)
        self._footer(contracts)

    def _empty(self) -> QLabel:
        if not self.service.config.get("active_channel"):
            text = "Choose your game folder in Settings › General first."
        else:
            text = "No contracts yet. Accept one in game and it shows here."
        w = label(text, "muted", wrap=True)
        return w

    def _footer(self, contracts) -> None:
        hidden = [c for c in self.store.active.values() if c.hidden]
        parts = []
        if contracts:
            n = len(contracts)
            parts.append(f"{n} contract{'s' if n != 1 else ''}")
        unsure = any(
            lg.sureness(f) != "sure"
            for c in contracts
            for lg in c.legs
            for f in ("scu", "cargo", "pickup", "dropoff")
        )
        if unsure:  # the log didn't say everything: tell them the ? and ~ can be fixed
            parts.append("Click a ? or ~ to fix it")
        if hidden:
            parts.append(
                f'{len(hidden)} hidden · <a href="unhide" '
                f'style="color:{PALETTE["accent_light"]}">Show Them</a>'
            )
        self.footer.setText("  ·  ".join(parts))
        self.footer.setVisible(bool(parts))

    # By Stop
    def _stop_row(self, stop) -> QWidget:
        row = QFrame()
        row.setObjectName("boardRow")
        v = QVBoxLayout(row)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        head = QHBoxLayout()
        grip = QPushButton("⠿")
        grip.setObjectName("noteTool")
        grip.setFixedSize(24, 24)
        grip.setToolTip("Drag to reorder, or click for a menu")
        grip.setAccessibleName(f"Move {stop.place or 'this stop'}")
        grip.setCursor(Qt.CursorShape.SizeVerCursor)
        grip.setProperty("place", stop.place)
        grip.installEventFilter(self)
        head.addWidget(grip)
        name = QLabel()
        name.setObjectName("boardPlace")
        name.setTextFormat(Qt.TextFormat.RichText)
        first = stop.steps[0]
        name.setText(
            f"<b>{escape(stop.place)}</b>"
            if stop.place
            else _field("", "unknown", f"dropoff:{first.leg_id}")
        )
        name.linkActivated.connect(self._fill)
        head.addWidget(name, 1)
        v.addLayout(head)
        for step in sorted(stop.steps, key=lambda x: x.done):  # what's left first
            v.addLayout(self._step_line(step))
        return row

    def _step_line(self, step) -> QHBoxLayout:
        h = QHBoxLayout()
        h.setContentsMargins(28, 0, 0, 0)
        tick = QCheckBox()
        tick.setChecked(step.done)
        tick.setAccessibleName(f"{WHAT[step.what]} {step.cargo} done")
        tick.toggled.connect(lambda on, lid=step.leg_id: self.cross_off(lid, on))
        h.addWidget(tick)
        leg = self._leg(step.leg_id)
        sure = leg.sureness if leg else (lambda _f: "sure")
        scu = _field(step.scu, sure("scu"), f"scu:{step.leg_id}")
        cargo = _field(step.cargo, sure("cargo"), f"cargo:{step.leg_id}")
        text = f"{WHAT[step.what]} {scu} SCU {cargo}"
        text += f"  {_muted('(' + step.contract + ')')}"
        if step.done:
            text = f"<s>{text}</s>"
        line = QLabel(text)
        line.setTextFormat(Qt.TextFormat.RichText)
        line.setWordWrap(True)
        line.linkActivated.connect(self._fill)
        h.addWidget(line, 1)
        return h

    # By Contract
    def _contract_row(self, c) -> QWidget:
        row = QFrame()
        row.setObjectName("boardRow")
        v = QVBoxLayout(row)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        head = QHBoxLayout()
        title = escape(c.title or "Contract")
        if c.shared:
            title += f"  {_muted('Shared')}"
        name = QLabel(f"<b>{title}</b>")
        name.setTextFormat(Qt.TextFormat.RichText)
        head.addWidget(name, 1)
        for text, fn in (("Hide", self.hide_contract), ("Remove", self.remove_contract)):
            b = QPushButton(text)
            b.setObjectName("boardAction")
            b.setAccessibleName(f"{text} {c.title}")
            b.clicked.connect(lambda _=False, cid=c.id, f=fn: f(cid))
            head.addWidget(b)
        v.addLayout(head)
        short = one_place(c)
        if short:
            v.addWidget(label(short, "muted"))
        for lg in sorted(c.legs, key=lambda lg: lg.order):
            h = QHBoxLayout()
            h.setContentsMargins(12, 0, 0, 0)
            tick = QCheckBox()
            tick.setChecked(lg.done)
            tick.setAccessibleName(f"{lg.cargo} done")
            tick.toggled.connect(lambda on, lid=lg.id: self.cross_off(lid, on))
            h.addWidget(tick)
            scu = _field(lg.scu, lg.sureness("scu"), f"scu:{lg.id}")
            cargo = _field(lg.cargo, lg.sureness("cargo"), f"cargo:{lg.id}")
            frm = (
                _field(lg.pickup, lg.sureness("pickup"), f"pickup:{lg.id}") + " → "
                if lg.pickup
                else ""
            )
            to = _field(lg.dropoff, lg.sureness("dropoff"), f"dropoff:{lg.id}")
            text = f"{scu} SCU {cargo}  ·  {frm}{to}"
            line = QLabel(f"<s>{text}</s>" if lg.done else text)
            line.setTextFormat(Qt.TextFormat.RichText)
            line.setWordWrap(True)
            line.linkActivated.connect(self._fill)
            h.addWidget(line, 1)
            v.addLayout(h)
        return row

    # By Cargo
    def _cargo_row(self, line) -> QWidget:
        where = ""
        if line.froms:
            where += ", ".join(line.froms) + " → "
        where += ", ".join(line.tos) or "?"
        w = QLabel(f"<b>{escape(line.cargo or '?')}</b>  {line.scu or '?'} SCU  ·  {escape(where)}")
        w.setTextFormat(Qt.TextFormat.RichText)
        w.setWordWrap(True)
        return w

    # -- changes the player makes --
    def _leg(self, leg_id: str):
        cid = leg_id.rsplit(":", 1)[0]
        c = self.store.active.get(cid)
        return next((lg for lg in c.legs if lg.id == leg_id), None) if c else None

    def cross_off(self, leg_id: str, done: bool) -> None:
        leg = self._leg(leg_id)
        if leg is None or leg.done == done:
            return
        leg.done = done
        self._save()
        self.refresh()
        self._active()

    def hide_contract(self, contract_id: str) -> None:
        c = self.store.active.get(contract_id)
        if c is not None:
            c.hidden = True
            self._save()
            self.refresh()

    def remove_contract(self, contract_id: str, ask: bool = True) -> bool:
        from dudecmd.ui.widgets.confirm import confirm

        c = self.store.active.get(contract_id)
        if c is None:
            return False
        self.idle.stop()
        ok = not ask or confirm(
            self,
            "Remove Contract",
            f"Remove {c.title or 'this contract'} from the board? It's still active in "
            "the game; this only takes it off the board.",
            "Remove",
        )
        self._active()
        if ok:
            self.store.remove(contract_id)
            self._save()
            self.refresh()
        return ok

    def _footer_link(self, link: str) -> None:
        if link == "unhide":
            for c in self.store.active.values():
                c.hidden = False
            self._save()
            self.refresh()

    def _fill(self, link: str) -> None:
        """Fill in a field that isn't sure. What the player sets counts as sure."""
        name, leg_id = link.split(":", 1)
        leg = self._leg(leg_id)
        if leg is None:
            return
        self.idle.stop()
        title = {"scu": "SCU", "cargo": "Cargo", "pickup": "Pick Up At", "dropoff": "Drop Off At"}
        if name == "scu":
            value, ok = QInputDialog.getInt(self, "SCU", "How many SCU?", leg.scu or 1, 1, 100000)
        else:
            game = self.game()
            names = sorted(game.cargo if name == "cargo" else game.places)
            current = str(getattr(leg, name) or "")
            if current and current not in names:
                names.insert(0, current)
            at = names.index(current) if current in names else 0
            value, ok = QInputDialog.getItem(
                self, title[name], f"{title[name]}:", names or [current], at, True
            )
            value = " ".join(str(value).split())
        self._active()
        if ok and value:
            leg.put(name, value, "sure", "hand")
            self._save()
            self.refresh()

    # -- reordering stops --
    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        place = obj.property("place") if isinstance(obj, QPushButton) else None
        if place is None:
            return super().eventFilter(obj, event)
        t = event.type()
        if t == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self._moving = (place, QCursor.pos().y())
            return True
        if t == QEvent.Type.MouseMove and self._moving is not None:
            self._active()
            return True
        if t == QEvent.Type.MouseButtonRelease and self._moving is not None:
            place, y0 = self._moving
            self._moving = None
            if abs(QCursor.pos().y() - y0) < 6:
                self._stop_menu(obj, place)
            else:
                self.move_to(place, self._index_at(QCursor.pos().y()))
            return True
        return super().eventFilter(obj, event)

    def _index_at(self, global_y: int) -> int:
        for i, (_place, row) in enumerate(self._stop_rows):
            mid = row.mapToGlobal(row.rect().center()).y()
            if global_y < mid:
                return i
        return len(self._stop_rows)

    def _stop_menu(self, button, place: str) -> None:
        i = [p for p, _r in self._stop_rows].index(place)
        m = QMenu(self)
        m.addAction("Move to Top").triggered.connect(lambda: self.move_to(place, 0))
        up = m.addAction("Move Up")
        up.setEnabled(i > 0)
        up.triggered.connect(lambda: self.move_to(place, i - 1))
        down = m.addAction("Move Down")
        down.setEnabled(i < len(self._stop_rows) - 1)
        down.triggered.connect(lambda: self.move_to(place, i + 2))
        self.idle.stop()
        m.exec(button.mapToGlobal(button.rect().bottomLeft()))
        self._active()

    def move_to(self, place: str, index: int) -> None:
        """Put a stop at `index` (counted before it's taken out, like a drop position)."""
        places = [p for p, _r in self._stop_rows]
        if place in places and places.index(place) < index:
            index -= 1
        self.store.stop_order = move_stop(self.store.stop_order, self._stops, place, index)
        self._save()
        self.refresh()
        self._active()

    # -- saving --
    def _save(self) -> None:
        try:
            self.store.save()
        except OSError:
            pass  # the next change tries again
        self.changed.emit()

    def _save_config(self) -> None:
        from dudecmd.store.config import save_config

        try:
            save_config(self.service.config)
        except OSError:
            pass


class ContractStrip(PanelOverlay):
    """The Contract Board's small size: one line with the next stop, in the board's spot
    and at its width, while the board is closed. Not an overlay of its own: no box in
    Arrange All. Passive: click-through, never takes focus."""

    MIN_W, MIN_H = 220, 36
    DEFAULT = QRect(80, 80, 420, 40)

    def __init__(self, service, store: ContractStore, parent=None, *, board=None) -> None:
        super().__init__(service, "contract_strip", "Contract Board", parent)
        self.store = store
        self.board = board  # the full size: the small size takes its spot
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 6, 12, 6)
        lay.setSpacing(10)
        name = QLabel("Contract Board")
        name.setObjectName("noteTitle")
        lay.addWidget(name)
        self.text = QLabel()
        self.text.setObjectName("stripText")
        lay.addWidget(self.text, 1)
        self.setAccessibleName("Contract Board, small")
        self._set_interactive(False)
        self.setGeometry(self.saved_geometry())
        self.refresh()

    @property
    def cfg(self) -> dict:
        return contracts_cfg(self.service.config).setdefault("strip", {})

    def saved_geometry(self) -> QRect:
        """The board's top-left corner and width; its own height."""
        if self.board is None:
            return super().saved_geometry()
        g = self.board.saved_geometry()
        return self.fit(QRect(g.x(), g.y(), max(self.MIN_W, g.width()), self.DEFAULT.height()))

    @property
    def status(self) -> str:
        return "shown" if self._wanted() else "idle"

    def _full_open(self) -> bool:
        return self.board is not None and (self.board.editing or self.board.arranging)

    def _wanted(self) -> bool:
        return (
            bool(contracts_cfg(self.service.config).get("strip_on"))
            and bool(self.text.text())
            and not self._full_open()
        )

    def start_editing(self) -> None:
        """Never clickable: only Arrange All moves it."""

    def refresh(self) -> None:
        self.text.setText(summary(self.store.board(), self.store.stop_order))
        if not self.arranging:
            self.show_when_closed()

    def show_when_closed(self) -> None:
        if self._wanted() and not self.suppressed:
            self.setGeometry(self.saved_geometry())
            self.show()
        else:
            self.hide()

    def arranging_changed(self) -> None:
        if self.arranging and not self.text.text():
            self.text.setText("Next: Brookfield: pick up 12 SCU Waste")  # a sample to place
        elif not self.arranging:
            self.text.setText(summary(self.store.board(), self.store.stop_order))

    def geometry_kept(self) -> None:
        from dudecmd.store.config import save_config

        try:
            save_config(self.service.config)
        except OSError:
            pass
