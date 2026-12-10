"""The Price Check overlay (spec 7B.5, 7B.6, F3 to F5). Overlay only (Q16).

An overlay you can click (PanelOverlay). Type to search the local catalog, or say "price
check quantainium" to open straight on the answer. A commodity shows where to sell and
where to buy; an item, where to buy and sell it; both, the going rate between players and
their live listings. Every number says how old it is, and the footer says it's from UEX.

Calls to UEX run on a worker thread, only while Price Check is open or a lookup was asked
for. The item list (one call per category) fills in while it's open; search works on what
has arrived.
"""

from __future__ import annotations

import threading
import time
import webbrowser
from html import escape

from PySide6.QtCore import QRect, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from dudecmd.market import catalog as catalog_mod
from dudecmd.market import results
from dudecmd.market.api import SITE, UexClient, UexError, page_url
from dudecmd.market.catalog import Entry
from dudecmd.market.search import Index
from dudecmd.ui.overlays.panel import GRIP, PanelOverlay
from dudecmd.ui.widgets.common import PALETTE, join_segments, label

ROWS = 25  # places shown per list
RECENT = 8
ALL_SYSTEMS = "All systems"
VIEWS = {
    "commodity": (("sell", "Where to Sell"), ("buy", "Where to Buy"), ("market", "Players")),
    "item": (("buy", "Where to Buy"), ("sell", "Where to Sell"), ("market", "Players")),
}


def prices_cfg(config: dict) -> dict:
    return config.setdefault("prices", {})


def _muted(text: str) -> str:
    return f'<span style="color:{PALETTE["muted"]}">{escape(text)}</span>'


class PriceCheck(PanelOverlay):
    _done = Signal(object)  # (callback, result) from a worker thread

    MIN_W, MIN_H = 420, 300
    DEFAULT = QRect(80, 120, 520, 480)

    def __init__(self, service, client: UexClient | None = None, cache=None, parent=None):
        super().__init__(service, "prices", "Price Check", parent)
        self.client = client or UexClient()
        self._cache = cache
        self.index: Index | None = None
        self.catalog = None
        self.entry: Entry | None = None
        self.view = ""
        self.rows: dict[str, object] = {}  # what was fetched for the entry shown
        self.pending = ""  # a spoken lookup waiting for the catalog
        self._loading = False
        self._done.connect(lambda pair: pair[0](pair[1]))
        self.setAccessibleName("Price Check")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(GRIP, GRIP, GRIP, GRIP)
        lay.setSpacing(6)
        self.bar = QFrame()
        self.bar.setObjectName("noteBar")
        bl = QHBoxLayout(self.bar)
        bl.setContentsMargins(6, 2, 2, 2)
        title = QLabel("Price Check")
        title.setObjectName("noteTitle")
        title.setCursor(Qt.CursorShape.SizeAllCursor)
        bl.addWidget(title, 1)
        close = QPushButton("✕")
        close.setObjectName("noteTool")
        close.setFixedSize(28, 26)
        close.setToolTip("Close (Esc)")
        close.setAccessibleName("Close Price Check")
        close.clicked.connect(self.stop_editing)
        bl.addWidget(close)
        lay.addWidget(self.bar)

        self.search = QLineEdit()
        self.search.setObjectName("priceSearch")
        self.search.setPlaceholderText("Search commodities and items")
        self.search.setAccessibleName("Search commodities and items")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._typed)
        self.search.returnPressed.connect(self._open_selected)
        self.search.installEventFilter(self)
        lay.addWidget(self.search)
        self.status_label = label("", "muted", wrap=True)
        self.status_label.setVisible(False)
        lay.addWidget(self.status_label)

        self.stack = QStackedWidget()
        self.list = QListWidget()
        self.list.setObjectName("priceList")
        self.list.setAccessibleName("Results")
        self.list.itemActivated.connect(
            lambda it: self.show_entry(it.data(Qt.ItemDataRole.UserRole))
        )
        self.list.itemClicked.connect(lambda it: self.show_entry(it.data(Qt.ItemDataRole.UserRole)))
        self.stack.addWidget(self.list)
        self.detail = QWidget()
        self.detail.setObjectName("boardBody")
        dl = QVBoxLayout(self.detail)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(6)
        head = QHBoxLayout()
        back = QPushButton("Back")
        back.setObjectName("boardAction")
        back.setToolTip("Back to the results")
        back.clicked.connect(self.back)
        head.addWidget(back)
        self.name = QLabel()
        self.name.setObjectName("boardPlace")
        self.name.setTextFormat(Qt.TextFormat.RichText)
        self.name.setWordWrap(True)
        head.addWidget(self.name, 1)
        self.open_uex = QPushButton("Open on UEX")
        self.open_uex.setObjectName("boardAction")
        self.open_uex.clicked.connect(self._open_on_uex)
        head.addWidget(self.open_uex)
        dl.addLayout(head)
        seg = QHBoxLayout()
        self.views = QButtonGroup(self)
        self.view_buttons: list[QPushButton] = []
        for i in range(3):
            b = QPushButton()
            b.setObjectName("segment")
            b.setProperty("edge", ("first", "middle", "last")[i])
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, n=i: self._pick_view(n))
            self.views.addButton(b)
            self.view_buttons.append(b)
            seg.addWidget(b)
        join_segments(self.views)
        seg.addStretch(1)
        self.system = QComboBox()
        self.system.setAccessibleName("Star system")
        self.system.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.system.currentTextChanged.connect(lambda _t: self._render())
        seg.addWidget(self.system)
        dl.addLayout(seg)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("boardScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.viewport().setAutoFillBackground(False)
        dl.addWidget(self.scroll, 1)
        self.stack.addWidget(self.detail)
        lay.addWidget(self.stack, 1)

        self.footer = QLabel()
        self.footer.setObjectName("muted")
        self.footer.setTextFormat(Qt.TextFormat.RichText)
        self.footer.setOpenExternalLinks(True)
        lay.addWidget(self.footer)

        self.drag_by(self.bar, title)
        self._set_interactive(False)
        self.setGeometry(self.saved_geometry())
        self._footer()

    # -- the panel's side --
    @property
    def cfg(self) -> dict:
        return prices_cfg(self.service.config).setdefault("overlay", {})

    @property
    def status(self) -> str:
        return "idle"  # closed, it's hidden; Hide All brings nothing back

    @property
    def cache(self):
        if self._cache is None:
            from dudecmd.market.cache import Cache

            self._cache = Cache(self.client)
        return self._cache

    def opened(self) -> None:
        self._ensure_catalog()
        self.search.setFocus()
        self.search.selectAll()
        if not self.search.text() and self.entry is None:
            self._show_recent()

    def geometry_kept(self) -> None:
        self._save_config()

    # -- looking things up --
    def lookup(self, words: str) -> None:
        """A spoken lookup: open on the answer, or on the choices when it isn't clear."""
        self.start_editing()
        self.entry = None
        self.stack.setCurrentIndex(0)
        self.search.setText(words)
        if self.index is None or not self.index.entries:
            self.pending = words  # answered once the list arrives
            return
        self._resolve(words)

    def _resolve(self, words: str) -> None:
        entry, hits = self.index.resolve(words)
        if entry is not None:
            self.show_entry(entry)
        elif not hits and self.catalog is not None and not self.catalog.complete:
            self.pending = words  # maybe in a category still on its way
        elif not hits:
            self._say(f"Nothing called “{words}” on UEX. Try another name.")

    def _typed(self, text: str) -> None:
        self._active()
        if self.stack.currentIndex() == 1 and text:
            self.stack.setCurrentIndex(0)
        if not text.strip():
            self._show_recent()
            return
        self.list.clear()
        if self.index is None:
            return
        for hit in self.index.search(text):
            self._add_item(hit.entry)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _add_item(self, e: Entry) -> None:
        it = QListWidgetItem(f"{e.name}    {e.group}")
        it.setData(Qt.ItemDataRole.UserRole, e)
        it.setToolTip(e.group)
        self.list.addItem(it)

    def _show_recent(self) -> None:
        self.list.clear()
        if self.catalog is None:
            return
        for kind, entry_id in self.cfg.get("recent") or []:
            e = self.catalog.by_id(kind, int(entry_id))
            if e is not None:
                self._add_item(e)

    def _open_selected(self) -> None:
        it = self.list.currentItem() or (self.list.item(0) if self.list.count() else None)
        if it is not None:
            self.show_entry(it.data(Qt.ItemDataRole.UserRole))

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        from PySide6.QtCore import QEvent

        if obj is self.search and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.list.count():
                row = self.list.currentRow() + (1 if event.key() == Qt.Key.Key_Down else -1)
                self.list.setCurrentRow(max(0, min(row, self.list.count() - 1)))
                return True
            self._active()
        return super().eventFilter(obj, event)

    def back(self) -> None:
        self.stack.setCurrentIndex(0)
        self.search.setFocus()
        self._footer()
        self._typed(self.search.text())

    # -- one entry --
    def show_entry(self, e: Entry) -> None:
        if e is None:
            return
        self._active()
        self.entry = e
        recent = [r for r in self.cfg.get("recent") or [] if r != [e.kind, e.id]]
        self.cfg["recent"] = [[e.kind, e.id], *recent][:RECENT]
        self._save_config()
        self.name.setText(f"<b>{escape(e.name)}</b>  {_muted(e.group)}")
        for b, (_key, text) in zip(self.view_buttons, VIEWS[e.kind], strict=True):
            b.setText(text)
        self.rows = {}
        self.stack.setCurrentIndex(1)
        self._pick_view(0)

    def _pick_view(self, n: int) -> None:
        self._active()
        self.view_buttons[n].setChecked(True)
        self.view = VIEWS[self.entry.kind][n][0]
        self._fetch()
        self._render()

    def _requests(self) -> list[tuple[str, dict]]:
        e = self.entry
        if self.view == "market":
            item = e.id_item if e.kind == "commodity" else e.id
            return [("marketplace_prices_averages", {"id_item": item})] if item else []
        if e.kind == "commodity":
            return [("commodities_prices", {"id_commodity": e.id})]
        return [("items_prices", {"id_item": e.id})]

    def _fetch(self, listings: bool = False) -> None:
        reqs = self._requests()
        if listings:
            item = self.entry.id_item if self.entry.kind == "commodity" else self.entry.id
            reqs = [("marketplace_listings", {"id_item": item})]
        for resource, params in reqs:
            key = (resource, tuple(sorted(params.items())))
            if key in self.rows and resource != "marketplace_listings":
                continue
            self.rows[key] = None  # on its way
            entry = self.entry

            def work(resource=resource, params=params):
                try:
                    return self.cache.get(resource, **params)
                except UexError as exc:
                    return exc

            def done(answer, key=key, entry=entry):
                if entry is not self.entry:
                    return  # the player moved on
                self.rows[key] = answer
                self._active()
                self._render()

            self._run(work, done)

    def _answer(self, resource: str):
        return next(
            (v for (r, _p), v in self.rows.items() if r == resource),
            None,
        )

    def _render(self) -> None:
        if self.entry is None:
            return
        body = QWidget()
        body.setObjectName("boardBody")
        v = QVBoxLayout(body)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(4)
        resource = (
            "marketplace_prices_averages"
            if self.view == "market"
            else ("commodities_prices" if self.entry.kind == "commodity" else "items_prices")
        )
        ans = self._answer(resource)
        self.system.setVisible(self.view != "market")
        if ans is None:
            v.addWidget(label("Asking UEX.", "muted"))
        elif isinstance(ans, UexError):
            v.addWidget(label(str(ans), "warningText", wrap=True))
        elif self.view == "market":
            self._market(v, ans)
        else:
            self._places(v, ans)
        v.addStretch(1)
        self.scroll.setWidget(body)
        self._footer(ans if not isinstance(ans, UexError) else None)

    def _systems(self, rows) -> str:
        names = results.systems(rows)
        current = self.system.currentText()
        self.system.blockSignals(True)
        self.system.clear()
        self.system.addItems([ALL_SYSTEMS, *names])
        if current in names:
            self.system.setCurrentText(current)
        self.system.blockSignals(False)
        chosen = self.system.currentText()
        return "" if chosen == ALL_SYSTEMS else chosen

    def _places(self, v, ans) -> None:
        system = self._systems(ans.data)
        rows = results.places(ans.data, self.view, system)
        if not rows:
            where = f" in {system}" if system else ""
            text = (
                f"No shop sells it{where}, as far as UEX knows."
                if self.view == "buy"
                else f"No shop buys it{where}, as far as UEX knows."
            )
            v.addWidget(label(text, "muted", wrap=True))
            return
        unit = " / SCU" if self.entry.kind == "commodity" else ""
        for p in rows[:ROWS]:
            scu = ""
            if p.scu:
                scu = f" · {p.scu:,} SCU {'demand' if self.view == 'sell' else 'in stock'}"
            when = results.since(p.updated)
            line = QLabel(
                f"<b>{escape(results.money(p.price))}</b>{unit} · {escape(p.terminal)}<br>"
                + _muted(f"{p.where} · {p.system}{scu}" + (f" · {when}" if when else ""))
            )
            line.setTextFormat(Qt.TextFormat.RichText)
            line.setWordWrap(True)
            v.addWidget(line)

    def _market(self, v, ans) -> None:
        rates = results.rates(ans.data)
        if not rates:
            v.addWidget(label("No player has listed it on UEX lately.", "muted", wrap=True))
        for r in rates:
            who = "Players selling" if r.operation == "sell" else "Players buying"
            quality = f", quality {r.quality}" if r.quality else ""
            n = f"{r.listings} listing{'s' if r.listings != 1 else ''}"
            thin = "  ·  few listings, a rough guide" if r.thin else ""
            line = QLabel(
                f"<b>{escape(results.money(r.average))}</b> · {escape(who + quality)}<br>"
                + _muted(
                    f"7 days {results.money(r.week)} · 30 days {results.money(r.month)} · {n}"
                    + thin
                )
            )
            line.setTextFormat(Qt.TextFormat.RichText)
            line.setWordWrap(True)
            v.addWidget(line)
        live = self._answer("marketplace_listings")
        if live is None and not any(r == "marketplace_listings" for r, _p in self.rows):
            more = QPushButton("Show Listings")
            more.setObjectName("boardAction")
            more.setToolTip("Asks UEX for the listings up right now")
            more.clicked.connect(lambda: (self._fetch(listings=True), self._render()))
            v.addWidget(more, 0, Qt.AlignmentFlag.AlignLeft)
            return
        v.addWidget(label("Listings now", "muted"))
        if live is None:
            v.addWidget(label("Asking UEX.", "muted"))
            return
        if isinstance(live, UexError):
            v.addWidget(label(str(live), "warningText", wrap=True))
            return
        shown = results.listings(live.data)
        if not shown:
            v.addWidget(label("No listings up right now.", "muted"))
        for x in shown[:ROWS]:
            what = "Selling" if x.operation == "sell" else "Buying"
            ends = f" · ends {self._until(x.expires)}" if x.expires else ""
            q = f" · quality {x.quality}" if x.quality else ""
            line = QLabel(
                f"<b>{escape(results.money(x.price))}</b> · {escape(what)}<br>"
                + _muted(f"{x.location}{q} · {x.seller}{ends}")
            )
            line.setTextFormat(Qt.TextFormat.RichText)
            line.setWordWrap(True)
            v.addWidget(line)

    @staticmethod
    def _until(epoch: int) -> str:
        left = epoch - time.time()
        if left <= 0:
            return "soon"
        if left < 36 * 3600:
            return f"in {max(1, round(left / 3600))} h"
        return f"in {round(left / 86400)} days"

    def _footer(self, ans=None) -> None:
        link = f'<a href="{SITE}" style="color:{PALETTE["accent_light"]}">UEX</a>'
        text = f"Prices from {link}, reported by players"
        if ans is not None:
            text += " · " + escape(f"updated {results.age(ans.age_s())}")
            if ans.error:
                text += " · " + escape(ans.error)
        self.footer.setText(text)

    def _open_on_uex(self) -> None:
        if self.entry is not None:
            webbrowser.open(page_url(self.entry.kind, self.entry.slug))

    # -- the catalog --
    def _ensure_catalog(self) -> None:
        if self.catalog is None:
            self.catalog = catalog_mod.load(self.cache)  # what's stored: no calls
            self.index = Index(self.catalog.entries)
        if self._loading:
            return
        stale = not self.cache.fresh("commodities") or not self.catalog.complete
        if stale or not self.catalog.entries:
            self._loading = True
            self._load_step(first=True)

    def _load_step(self, first: bool = False) -> None:
        def work():
            return catalog_mod.load(self.cache, calls=2 if first else 1)

        before = (len(self.catalog.entries), len(self.catalog.loaded)) if self.catalog else (0, 0)

        def done(cat):
            had = len(self.index.entries) if self.index else 0
            moved = (len(cat.entries), len(cat.loaded)) != before
            self.catalog = cat
            if len(cat.entries) != had:
                self.index = Index(cat.entries)
                if self.stack.currentIndex() == 0:
                    self._typed(self.search.text())
            if self.pending and self.index.entries:
                words, self.pending = self.pending, ""
                self._resolve(words)
            total = len(cat.item_categories)
            if not cat.entries:
                self._say(
                    "UEX can't be reached right now, and there's no saved list yet. "
                    "Try again in a minute."
                )
                self._loading = False
            elif cat.complete or not self.editing:
                self._say("")
                self._loading = False  # closed: carry on next time it opens
            elif not moved:  # UEX stopped answering: search what's here, try next time
                self._say("UEX can't be reached right now. Searching the saved list.")
                self._loading = False
            else:
                self._say(f"Getting the item list from UEX: {len(cat.loaded)} of {total}.")
                QTimer.singleShot(0, self._load_step)

        self._run(work, done)

    def _say(self, text: str) -> None:
        self.status_label.setText(text)
        self.status_label.setVisible(bool(text))

    # -- plumbing --
    def _run(self, work, done) -> None:
        def go():
            try:
                result = work()
            except Exception as exc:  # noqa: BLE001 - shown, never raised in a thread
                result = UexError(str(exc) or "Something went wrong.")
            self._done.emit((done, result))

        threading.Thread(target=go, daemon=True, name="price-check").start()

    def _save_config(self) -> None:
        from dudecmd.store.config import save_config

        try:
            save_config(self.service.config)
        except OSError:
            pass
