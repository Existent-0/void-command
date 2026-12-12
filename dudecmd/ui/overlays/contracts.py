"""The Contract Board (spec 7.5, 7.6, D6 and D7). Overlay only (Q9).

The board is an overlay you can click (PanelOverlay): opened by its hotkey, "show
contracts", or Overlay Focus. Four views: Stops ("what do I do where?", with PICK UP and
DROP OFF under each place), Routes (From → To, the same cargo merged), Contracts, Cargo.
Contracts with nothing to haul are listed under Other Contracts in every view. Cross off a
leg with its box, drag a stop by its grip (or use its menu), fill in a field the game
didn't log ("not logged") or a "~" guess, hide or remove a contract.

Pinned, it stays on screen while you play, click-through like a pinned note, so you see
every stop at once without opening it.
"""

from __future__ import annotations

import time
from html import escape

from PySide6.QtCore import QEvent, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from dudecmd.contracts.board import (
    by_cargo,
    by_route,
    by_stop,
    move_stop,
    one_place,
    others,
    short_name,
)
from dudecmd.contracts.gamedata import GameData
from dudecmd.contracts.model import ContractStore
from dudecmd.ui.overlays.panel import GRIP, PanelOverlay
from dudecmd.ui.widgets.common import PALETTE, ShrinkTitle, join_segments, label

VIEWS = (("stop", "Stops"), ("route", "Routes"), ("contract", "Contracts"), ("cargo", "Cargo"))
WHAT = {"pickup": "Pick up", "dropoff": "Drop off"}
FRESH_S = 8  # a contract just read from a mobiGlas page stands out this long
# Each section says what it is in words; the color and arrow only help it stand out.
SECTION = {"pickup": ("↑", "PICK UP", "info"), "dropoff": ("↓", "DROP OFF", "success")}


def _muted(text: str) -> str:
    return f'<span style="color:{PALETTE["muted"]}">{escape(text)}</span>'


def _field(value, sure: str) -> str:
    """A field as it should read: sure plainly, a guess muted with "~", and one the game
    didn't log says so. Nothing unsure looks sure."""
    if sure == "unknown" or value in (None, ""):
        return _muted("not logged")
    if sure == "guess":
        return _muted(f"~{value}")
    return escape(str(value))


def _amount(leg, *, fresh: bool = False, reads: bool = False) -> str:
    """ "7 SCU Waste", "~Stims · SCU not logged", or "Cargo and SCU not logged".
    `reads`: mobiGlas pages are read, so a gap says how to fill it. `fresh`: just read
    from one, so it stands out for a moment."""
    if leg is None:
        return ""
    gaps = [f for f in ("cargo", "scu") if leg.sureness(f) == "unknown" or not getattr(leg, f)]
    if not gaps:
        text = (
            f"{_field(leg.scu, leg.sureness('scu'))} SCU {_field(leg.cargo, leg.sureness('cargo'))}"
        )
        if fresh:
            text = f'<span style="color:{PALETTE["success"]}"><b>{text}</b></span> ' + _muted(
                "· read from mobiGlas"
            )
        return text
    if len(gaps) == 2:
        return _muted("Open in mobiGlas for cargo and SCU" if reads else "Cargo and SCU not logged")
    if gaps == ["scu"]:
        gap = "· open in mobiGlas for SCU" if reads else "· SCU not logged"
        return f"{_field(leg.cargo, leg.sureness('cargo'))} {_muted(gap)}"
    gap = "· open in mobiGlas for cargo" if reads else "· cargo not logged"
    return f"{_field(leg.scu, leg.sureness('scu'))} SCU {_muted(gap)}"


def _section(what: str) -> QLabel:
    arrow, words, color = SECTION[what]
    w = QLabel(
        f'<span style="color:{PALETTE[color]}; font-weight:700; letter-spacing:1px">'
        f"{arrow} {words}</span>"
    )
    w.setObjectName("boardSection")
    w.setTextFormat(Qt.TextFormat.RichText)
    w.setContentsMargins(28, 4, 0, 0)
    w.setAccessibleName(words.title())
    return w


def contracts_cfg(config: dict) -> dict:
    return config.setdefault("contracts", {})


class ContractBoard(PanelOverlay):
    changed = Signal()  # the player changed something

    MIN_W, MIN_H = 380, 200
    DEFAULT = QRect(80, 120, 480, 420)

    def __init__(self, service, store: ContractStore, game=None, parent=None) -> None:
        super().__init__(service, "contracts", "Contract Board", parent)
        self.store = store
        self.game = game or (lambda: GameData.empty())  # called when a list is needed
        self.view = str(self.cfg.get("view") or "stop")
        self._moving: tuple[str, int] | None = None  # (place, start y) while dragging
        self.fresh: dict[str, float] = {}  # contract id -> until when it stands out
        self.setAccessibleName("Contract Board")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(GRIP, GRIP, GRIP, GRIP)
        lay.setSpacing(4)
        self.bar = QFrame()
        self.bar.setObjectName("noteBar")
        bl = QHBoxLayout(self.bar)
        bl.setContentsMargins(6, 2, 2, 2)
        bl.setSpacing(2)
        title = self.title = ShrinkTitle("Contract Board")
        title.setObjectName("noteTitle")
        title.setContentsMargins(0, 0, 8, 0)  # never right up against the tabs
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
        self.pin = QPushButton()
        self.pin.setObjectName("noteTool")
        self.pin.setFixedSize(28, 26)
        self.pin.setCheckable(True)
        self.pin.setChecked(self.pinned)
        self.pin.toggled.connect(self.set_pinned)
        bl.addWidget(self.pin)
        self._show_pin()
        bl.addWidget(self.opacity_button())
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
        self.footer.setWordWrap(True)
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
        """Hide All brings back a pinned board."""
        return "pinned" if self.pinned and not self.editing else "idle"

    @property
    def pinned(self) -> bool:
        return bool(contracts_cfg(self.service.config).get("pinned"))

    def set_pinned(self, on: bool) -> None:
        contracts_cfg(self.service.config)["pinned"] = bool(on)
        self._show_pin()
        self._save_config()
        if not self.editing and not self.arranging:
            self.show_when_closed()

    def _show_pin(self) -> None:
        from dudecmd.ui.overlays.note import show_pin_state

        on = self.pinned
        if self.pin.isChecked() != on:
            self.pin.blockSignals(True)
            self.pin.setChecked(on)
            self.pin.blockSignals(False)
        show_pin_state(self.pin, on, PALETTE["text"])
        tip = (
            "Pinned: stays on screen while you play"
            if on
            else "Not pinned: hides when you close it"
        )
        self.pin.setToolTip(tip)
        self.pin.setAccessibleName(tip)

    def show_when_closed(self) -> None:
        """Closed: on screen while pinned (click-through), hidden otherwise."""
        self._show_pin()
        if self.pinned and not self.suppressed:
            self.setGeometry(self.saved_geometry())
            self.show()
        else:
            self.hide()

    def show_pinned(self) -> None:
        """At start, and after Settings: a pinned board comes back on its own."""
        if not self.editing and not self.arranging:
            self.show_when_closed()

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
        contracts = self._contracts = self.store.board()
        if not contracts:
            v.addWidget(self._empty())
        elif self.view == "contract":
            for c in contracts:
                v.addWidget(self._contract_row(c))
        elif self.view == "cargo":
            for line in by_cargo(contracts):
                v.addWidget(self._cargo_row(line))
        elif self.view == "route":
            for route in by_route(contracts):
                v.addWidget(self._route_row(route))
        else:
            self._stops = by_stop(contracts, self.store.stop_order)
            self._stop_rows = []
            for stop in self._stops:
                row = self._stop_row(stop)
                self._stop_rows.append((stop.place, row))
                v.addWidget(row)
        rest = others(contracts) if self.view != "contract" else []
        if rest:  # nothing to haul: no stops or routes, but they're held all the same
            v.addWidget(self._others(rest))
        v.addStretch(1)
        # The old contents may hold the box or button being clicked right now: delete
        # them once the click is over. setWidget alone deletes at once, inside the click,
        # and Qt crashes.
        old = self.scroll.takeWidget()
        self.scroll.setWidget(body)
        if old is not None:
            old.hide()
            old.deleteLater()
        self._footer(contracts)

    def _empty(self) -> QLabel:
        if not self.service.config.get("active_channel"):
            text = "Choose your game folder in Settings › General first."
        else:
            text = "No contracts yet. Accept one in game and it shows here."
        w = label(text, "muted", wrap=True)
        return w

    # -- a contract read from a mobiGlas page --
    def mark_read(self, contract_id: str) -> None:
        """Make it stand out for FRESH_S; the caller refreshes the board."""
        self.fresh[contract_id] = time.monotonic() + FRESH_S
        QTimer.singleShot(FRESH_S * 1000 + 100, self, self._fresh_over)

    def _fresh_over(self) -> None:
        now = time.monotonic()
        gone = [cid for cid, until in self.fresh.items() if until <= now]
        for cid in gone:
            del self.fresh[cid]
        if gone:
            self.refresh()

    def _reads(self) -> bool:
        on = getattr(self.service, "contract_reading_on", None)
        return bool(on and on())

    def _amt(self, leg) -> str:
        if leg is None:
            return ""
        cid = leg.id.rsplit(":", 1)[0]
        fresh = self.fresh.get(cid, 0) > time.monotonic()
        return _amount(leg, fresh=fresh, reads=self._reads())

    def _footer(self, contracts) -> None:
        hidden = [c for c in self.store.active.values() if c.hidden]
        parts = []
        if contracts:
            n = len(contracts)
            parts.append(
                f"{n} contract{'s' if n != 1 else ''} · "
                f'<a href="clear" style="color:{PALETTE["accent_light"]}">Clear&nbsp;Board</a>'
            )
        no_scu = any(lg.scu is None for c in contracts for lg in c.legs if not lg.done)
        tip = ""
        # Rows say "open in mobiGlas" when pages are read; the tip is for when they aren't.
        if no_scu and self.cfg.get("scu_tip", True) and not self._reads():
            tip = (
                "<br>Missing SCU? Track the contract in mobiGlas, and the game usually "
                f'logs it. <a href="tip" style="color:{PALETTE["accent_light"]}">Hide&nbsp;Tip</a>'
            )
        if hidden:
            parts.append(
                f'{len(hidden)} hidden · <a href="unhide" '
                f'style="color:{PALETTE["accent_light"]}">Show Them</a>'
            )
        self.footer.setText("  ·  ".join(parts) + tip)
        self.footer.setVisible(bool(parts or tip))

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
        name.setText(f"<b>{escape(stop.place)}</b>" if stop.place else _muted("Place not logged"))
        head.addWidget(name, 1)
        v.addLayout(head)
        for what in ("pickup", "dropoff"):
            steps = [s for s in stop.steps if s.what == what]
            if not steps:
                continue
            v.addWidget(_section(what))
            for step in sorted(steps, key=lambda x: x.done):  # what's left first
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
        text = self._amt(leg)
        other = ""
        if leg is not None:  # where it goes from here, or came from
            if step.what == "pickup" and leg.dropoff:
                other = f"to {leg.dropoff}"
            elif step.what == "dropoff" and leg.pickup:
                other = f"from {leg.pickup}"
        c = self.store.active.get(step.leg_id.rsplit(":", 1)[0])
        name = short_name(c, self._contracts) if c is not None else step.contract
        text += " " + _muted("· " + " · ".join(x for x in (other, name) if x))
        if step.done:
            text = f"<s>{text}</s>"
        line = QLabel(text)
        line.setTextFormat(Qt.TextFormat.RichText)
        line.setWordWrap(True)
        h.addWidget(line, 1)
        return h

    # Routes
    def _route_row(self, route) -> QWidget:
        row = QFrame()
        row.setObjectName("boardRow")
        v = QVBoxLayout(row)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        frm = escape(route.frm) if route.frm else _muted("Pickup not logged")
        to = escape(route.to) if route.to else _muted("Drop-off not logged")
        arrow = f'<span style="color:{PALETTE["accent_light"]}">  →  </span>'
        head = QLabel(f"<b>{frm}</b>{arrow}<b>{to}</b>")
        head.setObjectName("boardPlace")
        head.setTextFormat(Qt.TextFormat.RichText)
        head.setWordWrap(True)
        v.addWidget(head)
        for line in route.lines:
            h = QHBoxLayout()
            h.setContentsMargins(12, 0, 0, 0)
            tick = QCheckBox()
            tick.setChecked(line.done)
            tick.setAccessibleName(f"{line.cargo or 'Cargo'} done")
            tick.toggled.connect(lambda on, ids=tuple(line.leg_ids): self.cross_off_all(ids, on))
            h.addWidget(tick)
            one = self._leg(line.leg_ids[0]) if len(line.leg_ids) == 1 else None
            if one is not None:
                text = self._amt(one)
            else:
                scu = f"{line.scu} SCU " if line.scu is not None else ""
                cargo = escape(line.cargo) if line.cargo else ""
                gaps = [w for w, ok in (("cargo", cargo), ("SCU", scu)) if not ok]
                text = f"{scu}{cargo}".strip()
                if gaps:
                    text = (text + " · " if text else "") + _muted("Not logged: " + ", ".join(gaps))
            if line.contracts > 1:
                text += "  " + _muted(f"{line.contracts} contracts")
            w = QLabel(f"<s>{text}</s>" if line.done else text)
            w.setTextFormat(Qt.TextFormat.RichText)
            w.setWordWrap(True)
            h.addWidget(w, 1)
            v.addLayout(h)
        return row

    # Contracts with nothing to haul
    def _others(self, contracts) -> QWidget:
        box = QFrame()
        box.setObjectName("boardRow")
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 6, 0, 0)
        v.setSpacing(4)
        head = QLabel(
            f'<span style="color:{PALETTE["muted"]}; font-weight:700; letter-spacing:1px">'
            "OTHER CONTRACTS</span>"
        )
        head.setTextFormat(Qt.TextFormat.RichText)
        v.addWidget(head)
        for c in contracts:
            title = escape(c.title or "Contract")
            lines = "".join(f"<br>{_muted('• ' + o)}" for o in c.objectives[-4:])
            w = QLabel(f"<b>{title}</b>{lines}")
            w.setTextFormat(Qt.TextFormat.RichText)
            w.setWordWrap(True)
            w.setContentsMargins(12, 0, 0, 0)
            v.addWidget(w)
        return box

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
        for o in c.objectives[-4:] if not c.legs else []:
            v.addWidget(label("• " + o, "muted", wrap=True))
        for lg in sorted(c.legs, key=lambda lg: lg.order):
            h = QHBoxLayout()
            h.setContentsMargins(12, 0, 0, 0)
            tick = QCheckBox()
            tick.setChecked(lg.done)
            tick.setAccessibleName(f"{lg.cargo} done")
            tick.toggled.connect(lambda on, lid=lg.id: self.cross_off(lid, on))
            h.addWidget(tick)
            frm = _field(lg.pickup, lg.sureness("pickup")) + " → " if lg.pickup else ""
            to = _field(lg.dropoff, lg.sureness("dropoff"))
            text = f"{self._amt(lg)}  ·  {frm}{to}"
            line = QLabel(f"<s>{text}</s>" if lg.done else text)
            line.setTextFormat(Qt.TextFormat.RichText)
            line.setWordWrap(True)
            h.addWidget(line, 1)
            v.addLayout(h)
        return row

    # By Cargo
    def _cargo_row(self, line) -> QWidget:
        frm = escape(", ".join(line.froms)) + " → " if line.froms else ""
        to = escape(", ".join(line.tos)) if line.tos else _muted("Drop-off not logged")
        if not line.cargo:
            cargo = _muted("Cargo not logged")
        elif line.guess:
            cargo = _muted(f"~{line.cargo}")
        else:
            cargo = f"<b>{escape(line.cargo)}</b>"
        gap = "· open in mobiGlas for SCU" if self._reads() else "· SCU not logged"
        scu = f"{line.scu} SCU" if line.scu is not None else _muted(gap)
        now = time.monotonic()
        if any(self.fresh.get(i.rsplit(":", 1)[0], 0) > now for i in line.leg_ids):
            cargo = f'<span style="color:{PALETTE["success"]}"><b>{escape(line.cargo)}</b></span>'
            scu = f'<span style="color:{PALETTE["success"]}"><b>{scu}</b></span>'
            to += " " + _muted("· read from mobiGlas")
        w = QLabel(f"{cargo}  {scu}  ·  {frm}{to}")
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

    def cross_off_all(self, leg_ids, done: bool) -> None:
        """A merged Routes line: every leg in it at once."""
        changed = False
        for lid in leg_ids:
            leg = self._leg(lid)
            if leg is not None and leg.done != done:
                leg.done = done
                changed = True
        if changed:
            self._save()
            self.refresh()
        self._active()

    def clear_board(self) -> None:
        from datetime import UTC, datetime

        self.store.clear("cleared", datetime.now(UTC).isoformat())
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
        """Off the board for good. Asked inside the board, so the question can't hide
        behind it. True when it was removed now (without asking)."""
        c = self.store.active.get(contract_id)
        if c is None:
            return False

        def remove() -> None:
            self.store.remove(contract_id)
            self._save()
            self.refresh()

        if not ask:
            remove()
            return True
        self.ask(
            f"Remove {c.title or 'this contract'} from the board? It's still active in "
            "the game; this only takes it off the board.",
            "Remove",
            remove,
        )
        return False

    def _footer_link(self, link: str) -> None:
        if link == "clear":
            self.ask(
                "Clear every contract off the board? They stay in the game. The board fills "
                "again as you accept contracts.",
                "Clear Board",
                self.clear_board,
            )
        if link == "tip":
            self.cfg["scu_tip"] = False
            self._save_config()
            self.refresh()
        if link == "unhide":
            for c in self.store.active.values():
                c.hidden = False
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
        m.exec(button.mapToGlobal(button.rect().bottomLeft()))
        m.deleteLater()  # made on every open: don't keep them all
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
