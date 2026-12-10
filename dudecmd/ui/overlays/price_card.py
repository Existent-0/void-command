"""The quick lookup card (spec Epic F): say "price check quantainium" and a small card
shows the three numbers that matter, then hides itself.

Passive like the Contract Strip: it never takes the mouse or the keyboard, so it never
pulls you out of the game. Arrange All moves it. For the full lists, open Price Check:
the card's lookup is at the top of its Recent list.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, QTimer
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

from dudecmd.market import results
from dudecmd.market.api import UexError
from dudecmd.market.catalog import Entry
from dudecmd.ui.overlays.panel import PanelOverlay
from dudecmd.ui.overlays.price_data import PriceData, prices_cfg, resources
from dudecmd.ui.overlays.price_parts import Elided, Tile
from dudecmd.ui.widgets.common import label

SHOW_S = 15  # how long the card stays up
CHOICES = 3


class PriceCard(PanelOverlay):
    MIN_W, MIN_H = 380, 130
    DEFAULT = QRect(80, 520, 520, 170)

    def __init__(self, service, data: PriceData, parent=None) -> None:
        super().__init__(service, "price_card", "Price Card", parent)
        self.data = data
        self.entry: Entry | None = None
        self.answers: dict[str, object] = {}
        self.words = ""
        self.showing_pin = False
        self.setAccessibleName("Price card")
        data.pin_changed.connect(lambda: self.show_pinned(fetch=True))
        self._hide = QTimer(self)
        self._hide.setSingleShot(True)
        self._hide.timeout.connect(self._time_up)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(8)
        head = QHBoxLayout()
        self.name = Elided("", "priceName")
        head.addWidget(self.name, 1)
        self.kind = label("", "tableHeading")
        head.addWidget(self.kind)
        lay.addLayout(head)
        self.tiles_row = QHBoxLayout()
        self.tiles_row.setSpacing(8)
        self.tiles = [Tile("", tab=False) for _ in range(3)]
        for t in self.tiles:
            self.tiles_row.addWidget(t)
        lay.addLayout(self.tiles_row)
        self.note = label("", "muted", wrap=True)
        lay.addWidget(self.note)
        self.foot = Elided("", "priceFoot")
        lay.addWidget(self.foot)
        lay.addStretch(1)
        self._set_interactive(False)
        self.setGeometry(self.saved_geometry())

    @property
    def cfg(self) -> dict:
        return prices_cfg(self.service.config).setdefault("card_overlay", {})

    @property
    def status(self) -> str:
        return "shown" if self.isVisible() and not self.arranging else "idle"

    def start_editing(self) -> None:
        """Never clickable: only Arrange All moves it."""

    def show_when_closed(self) -> None:
        if self._hide.isActive():
            return  # a lookup is up: it goes back to the pin, or away, on its own
        self.show_pinned(fetch=False)

    def _on(self) -> bool:
        return bool(prices_cfg(self.service.config).get("enabled"))

    # -- the pin --
    def show_pinned(self, fetch: bool = False) -> None:
        """Show the pinned result, if there is one; hide when there isn't."""
        e = self.data.pinned() if self._on() else None
        if e is None:
            self.showing_pin = False
            if not self._hide.isActive() and not self.arranging:
                self.hide()
            return
        if self._hide.isActive():
            return  # after the lookup that's up
        self.show_entry(e, remember=False, fetch=fetch, pinned=True)

    # -- a lookup --
    def lookup(self, words: str) -> None:
        self.showing_pin = False
        self.words = words
        self.entry = None
        self.answers = {}
        self._head(f"“{words}”", "")
        self.foot.setText("")
        self._tiles_visible(False)
        self.note.setText("Looking it up.")
        self._show()

        def answered(entry, hits):
            if self.words != words:
                return  # a newer lookup
            if entry is not None:
                self.show_entry(entry)
                return
            if hits:
                names = ", ".join(h.entry.name for h in hits[:CHOICES])
                self.note.setText(
                    f"Did you mean {names}? Say “price check” and the full name, or open "
                    "Price Check to pick one."
                )
            else:
                self.note.setText("Nothing by that name on UEX. Try another name.")
            self._show()

        self.data.resolve(words, answered)

    def show_entry(
        self, e: Entry, *, remember: bool = True, fetch: bool = True, pinned: bool = False
    ) -> None:
        self.entry = e
        self.answers = {}
        self.showing_pin = pinned
        if remember:
            self.data.remember(e)
        self._head(e.name, e.group)
        self.note.setText("")
        self.note.setVisible(False)
        self._tiles_visible(True)
        heads = (
            ("Best sell", "Best buy", "Players ask")
            if e.kind == "commodity"
            else ("Cheapest", "Sells for", "Players ask")
        )
        for t, h in zip(self.tiles, heads, strict=True):
            t.heading.setText(h)
            t.show_value("", "", "Asking UEX")
        for key in ("shops", "players"):
            req = resources(e).get(key)
            if req is None:
                self.answers[key] = "none"
                continue
            if not fetch:  # the pin at start-up: what's stored, no call
                self.answers[key] = self.data.stored(req[0], req[1]) or UexError(
                    "Open Price Check to update"
                )
                continue

            def done(answer, key=key, e=e):
                if e is not self.entry:
                    return
                self.answers[key] = answer
                self._render()

            self.data.fetch(req[0], req[1], done)
        self._render()
        self._show(timed=not pinned)

    def _render(self) -> None:
        e = self.entry
        if e is None:
            return
        shops, players = self.answers.get("shops"), self.answers.get("players")
        sides = ("sell", "buy") if e.kind == "commodity" else ("buy", "sell")
        unit = "/ SCU" if e.kind == "commodity" else ""  # aUEC is said once, below
        here = self.data.here
        for t, side in zip(self.tiles[:2], sides, strict=True):
            if shops is None:
                continue
            if isinstance(shops, (UexError, str)):
                t.show_value("–", "", str(shops) if self.showing_pin else "UEX can't be reached")
                continue
            # Where you are first (from the game log); anywhere when it isn't sold there.
            rows = (here and results.places(shops.data, side, here)) or results.places(
                shops.data, side
            )
            if rows:
                p = rows[0]
                where = p.where if p.system == here else f"{p.where}, {p.system}"
                t.show_value(results.amount(p.price), unit, where)
            else:
                t.show_value("–", "", "No shop " + ("buys it" if side == "sell" else "sells it"))
        t = self.tiles[2]
        if players is not None:
            ok = players if not isinstance(players, (UexError, str)) else None
            r = results.going_rate(results.rates(ok.data)) if ok else None
            if r is None:
                t.show_value("–", "", "No listings lately")
            else:
                n = f"{r.listings} listing{'s' if r.listings != 1 else ''}"
                t.show_value(results.amount(r.average), "", n + (", rough" if r.thin else ""))
        if shops is not None and not isinstance(shops, (UexError, str)):
            text = f"Prices in aUEC from UEX, asked {results.age(shops.age_s())}"
            if self.showing_pin:
                text = "Pinned · " + text
            self.foot.setText(text + (", offline" if shops.error else ""))

    # -- showing and hiding --
    def _head(self, name: str, group: str) -> None:
        self.name.setText(name)
        self.kind.setText(group)
        self.foot.setText("Pinned" if self.showing_pin else "From UEX")

    def _tiles_visible(self, on: bool) -> None:
        for t in self.tiles:
            t.setVisible(on)
        self.note.setVisible(not on)

    def _show(self, timed: bool = True) -> None:
        if self.suppressed or self.arranging:
            return
        if not self.isVisible():
            self.setGeometry(self.saved_geometry())
        self.show()
        self.raise_()
        if timed:
            seconds = float(prices_cfg(self.service.config).get("card_s") or SHOW_S)
            self._hide.start(int(seconds * 1000))

    def _time_up(self) -> None:
        """A lookup's time is up: back to the pin, or away."""
        if self.arranging:
            return
        self._hide.stop()
        self.words = ""
        self.show_pinned(fetch=False)

    def dismiss(self) -> None:
        self._hide.stop()
        self._time_up()

    def arranging_changed(self) -> None:
        if self.arranging and self.entry is None:
            self._head("Quantainium", "Commodity")  # a sample to place
            self._tiles_visible(True)
            for t, (h, v, s) in zip(
                self.tiles,
                (
                    ("Best sell", "88", "Shubin SAL-5, Pyro"),
                    ("Best buy", "–", "No shop sells it"),
                    ("Players ask", "–", "No listings lately"),
                ),
                strict=True,
            ):
                t.heading.setText(h)
                t.show_value(v, "/ SCU" if v != "–" else "", s)
        elif not self.arranging:
            self.words = ""
            self._hide.stop()
            self.hide()
            self.show_pinned(fetch=False)

    def geometry_kept(self) -> None:
        self.data.save()
