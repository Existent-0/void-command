"""Side panels that dock to a slim strip on their edge of the page, and the splitter that
holds them.

Hide a panel with its arrow, or drag the gap beside it: the panel follows the mouse all the
way down to a slim strip that says what it is, and when you let go it glides shut (or back
open, if you didn't drag it far). Click the strip, or drag the gap beside it, to bring it
back. Used by the Commands and Sequences pages.
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QRect, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QSizePolicy,
    QSplitter,
    QSplitterHandle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from dudecmd.ui.widgets.common import PALETTE, label

SLIDE_MS = 180  # docking and undocking glide this long
MIN_MIDDLE = 300  # what the panel in the middle keeps when a side panel comes back
PULL_PX = 6  # how far a drag goes before a docked panel starts coming out
SHUT_AT = 0.6  # let go narrower than this share of its narrowest, and a panel docks


class VerticalTab(QAbstractButton):
    """The slim strip a hidden panel leaves behind: an arrow and a sideways label,
    both centred in the strip. The whole strip is the button."""

    WIDTH = 30
    ARROW_H = 34

    def __init__(self, text: str, arrow: str = "‹", parent=None) -> None:
        super().__init__(parent)
        self.setText(text)
        self.arrow = arrow
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(self.WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.WIDTH, 200)

    def label_rect(self) -> QRect:
        """Where the sideways label is drawn, in the strip's coordinates."""
        f = QFont(self.font())
        f.setBold(True)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(self.text())
        th = fm.ascent() + fm.descent()
        top = self.ARROW_H + max(6, (self.height() - self.ARROW_H - tw) // 2)
        return QRect((self.width() - th) // 2, top, th, tw)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hover = self.underMouse()
        r = self.rect().adjusted(1, 1, -1, -1)
        p.setPen(QColor(PALETTE["accent"] if hover else PALETTE["border"]))
        p.setBrush(QColor(PALETTE["raised"] if hover else PALETTE["surface"]))
        p.drawRoundedRect(r, 6, 6)
        p.setPen(QColor(PALETTE["text"] if hover else PALETTE["accent_light"]))
        f = QFont(self.font())
        f.setBold(True)
        big = QFont(f)
        big.setPointSize(16)
        p.setFont(big)
        p.drawText(
            QRect(0, 4, self.width(), self.ARROW_H - 4), Qt.AlignmentFlag.AlignCenter, self.arrow
        )
        # Turned a quarter clockwise, the text's ascent runs to the right of its baseline,
        # so the baseline sits left of centre by half the glyph height.
        p.setFont(f)
        fm = QFontMetrics(f)
        box = self.label_rect()
        p.translate(box.left() + fm.descent(), box.top())
        p.rotate(90)
        p.drawText(0, 0, self.text())
        p.end()


class SideDock(QWidget):
    """A panel with a header and a hide button. Hidden, it docks to a slim strip on its
    edge of the page that says what it is; click the strip to bring it back."""

    toggled = Signal(bool)  # True when shown

    def __init__(self, body: QWidget, title: str, side: str = "right", parent=None) -> None:
        super().__init__(parent)
        self.body = body
        self.side = side
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.panel = QFrame()
        self.panel.setObjectName("editorDock")
        pl = QVBoxLayout(self.panel)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(14, 8, 8, 4)
        self.title = label(title, "dockTitle")
        head.addWidget(self.title)
        head.addStretch(1)
        self.hide_btn = QToolButton()
        self.hide_btn.setObjectName("dockButton")
        self.hide_btn.setText("›" if side == "right" else "‹")
        edge = "right" if side == "right" else "left"
        self.hide_btn.setToolTip(f"Hide the {title.lower()} (it stays docked on the {edge})")
        self.hide_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hide_btn.clicked.connect(lambda: self.set_shown(False))
        keep = self.hide_btn.sizePolicy()
        keep.setRetainSizeWhenHidden(True)  # the title doesn't shift when it's hidden
        self.hide_btn.setSizePolicy(keep)
        head.addWidget(self.hide_btn)
        pl.addLayout(head)
        pl.addWidget(body, 1)
        self.tab = VerticalTab(title, "‹" if side == "right" else "›")
        self.tab.setToolTip(f"Show the {title.lower()}")
        self.tab.clicked.connect(lambda: self.set_shown(True))
        if side == "right":
            lay.addWidget(self.panel, 1)
            lay.addWidget(self.tab)
        else:
            lay.addWidget(self.tab)
            lay.addWidget(self.panel, 1)
        self.shown = True
        self.tab.hide()

    def set_shown(self, on: bool) -> None:
        if on == self.shown:
            return
        self._show(on)
        self.toggled.emit(on)

    def _show(self, on: bool) -> None:
        """Swap between the panel and its strip, without telling anyone yet."""
        self.shown = on
        self.panel.setVisible(on)
        self.tab.setVisible(not on)
        if on:
            self.setMinimumWidth(0)
            self.setMaximumWidth(16777215)
        else:
            self.setFixedWidth(self.tab.width())

    def narrowest(self) -> int:
        """The width the panel's contents need."""
        return max(VerticalTab.WIDTH + 1, self.panel.minimumSizeHint().width())


class _Handle(QSplitterHandle):
    """The gap between two panels. Dragging it moves the panels like any splitter, but a
    side panel follows the mouse right down to its strip, and a docked one comes back out
    when you drag away from it."""

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._x = event.globalPosition().x()
            self.splitter().begin_drag(self)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if getattr(self, "_x", None) is not None:
            self.splitter().pull(self, event.globalPosition().x() - self._x)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        super().mouseReleaseEvent(event)
        if getattr(self, "_x", None) is not None:
            self._x = None
            self.splitter().end_drag(self)


class DockSplitter(QSplitter):
    """A row of panels where the SideDocks can be hidden to a strip, by their arrow or by
    dragging them past their narrowest. At least one panel always stays open."""

    def __init__(self, parent=None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setHandleWidth(12)
        self.setChildrenCollapsible(False)  # panels never snap to nothing; see _Handle
        self.slide_ms = SLIDE_MS
        self._docks: dict[SideDock, int] = {}  # each dock and the width it comes back at
        self._anim: QVariantAnimation | None = None
        self._drag: list[SideDock] = []  # docks that may follow the mouse this drag
        self._pulled: list[SideDock] = []  # docks brought out of their strip this drag
        self._landing: list[SideDock] = []  # docks gliding shut, shown as panels till then
        self._quiet = False  # a drag already placed the panels: don't glide on toggled
        self.splitterMoved.connect(self._moved)

    def createHandle(self) -> QSplitterHandle:  # noqa: N802
        return _Handle(self.orientation(), self)

    def add_dock(self, dock: SideDock, width: int) -> None:
        """Add a dock (as the next panel); width is how wide it opens by default."""
        self.addWidget(dock)
        self._docks[dock] = width
        dock.toggled.connect(lambda on, d=dock: self._toggled(d, on))
        self._collapsible()

    def addWidget(self, widget: QWidget) -> None:  # noqa: N802
        super().addWidget(widget)
        self._collapsible()

    def _open(self) -> list[int]:
        return [
            i
            for i in range(self.count())
            if not (isinstance(self.widget(i), SideDock) and not self.widget(i).shown)
        ]

    def _collapsible(self) -> None:
        """The last open panel can't be hidden."""
        open_ = self._open()
        for i in range(self.count()):
            self.setCollapsible(i, False)
            w = self.widget(i)
            if isinstance(w, SideDock):
                w.hide_btn.setVisible(not (w.shown and len(open_) == 1))

    def _can_close(self, dock: SideDock) -> bool:
        return dock.shown and len(self._open()) > 1

    def _beside(self, handle) -> tuple[QWidget | None, QWidget | None]:
        i = self.indexOf(handle)
        return self.widget(i - 1), self.widget(i)

    # -- dragging the gap --
    def begin_drag(self, handle) -> None:
        self._stop()
        self._pulled = []
        self._drag = [w for w in self._beside(handle) if isinstance(w, SideDock)]
        for dock in self._drag:
            if self._can_close(dock):
                dock.setMinimumWidth(VerticalTab.WIDTH)  # free to follow the mouse down

    def pull(self, handle, dx: float) -> None:
        """Dragging away from a docked panel brings it out, under the mouse."""
        left, right = self._beside(handle)
        for dock, opens in ((left, dx > PULL_PX), (right, dx < -PULL_PX)):
            if isinstance(dock, SideDock) and not dock.shown and opens:
                dock._show(True)
                dock.setMinimumWidth(VerticalTab.WIDTH)
                self._pulled.append(dock)
                self._collapsible()

    def end_drag(self, handle) -> None:
        """Let go: a panel left narrower than its contents glides shut, or back open to
        the width it needs if it wasn't dragged far."""
        drag, pulled = self._drag, self._pulled
        self._drag, self._pulled = [], []
        sizes = self.sizes()
        target = list(sizes)
        closing, snap = [], False
        for dock in drag:
            i = self.indexOf(dock)
            if not dock.shown:
                continue
            need = dock.narrowest()
            if sizes[i] >= need:
                self._docks[dock] = sizes[i]
                continue
            if sizes[i] < need * SHUT_AT and len(self._open()) - len(closing) > 1:
                closing.append(dock)
                continue
            # Not far enough to shut: back out to the width it needs (or had, if it was
            # just pulled out), taking the room from the biggest other open panel.
            want = max(need, self._docks.get(dock, need)) if dock in pulled else need
            others = [j for j in self._open() if j != i]
            if others:
                big = max(others, key=lambda j: target[j])
                give = min(want - sizes[i], max(0, target[big] - MIN_MIDDLE))
                target[i] += give
                target[big] -= give
                snap = True
        self._quiet = True
        try:
            for dock in pulled:
                if dock not in closing:
                    dock.toggled.emit(True)  # remembered as open
        finally:
            self._quiet = False
        self._collapsible()
        if snap:
            self._glide(sizes, target)
        else:
            self._settle_mins()
        for dock in closing:
            dock.set_shown(False)  # glides the rest of the way to its strip

    def _settle_mins(self) -> None:
        for dock in self._docks:
            if dock.shown:
                dock.setMinimumWidth(0)  # back to what its contents need

    def _moved(self, *_args) -> None:
        if self._drag:
            return  # end_drag decides once the mouse lets go
        sizes = self.sizes()
        for dock in self._docks:
            i = self.indexOf(dock)
            if dock.shown and sizes[i] >= dock.narrowest():
                self._docks[dock] = sizes[i]

    def _toggled(self, dock: SideDock, shown: bool) -> None:
        """A dock opened or closed: the biggest open panel gives or takes the room."""
        self._collapsible()
        if self._quiet:
            return
        sizes = self.sizes()
        if sum(sizes) == 0:  # not laid out yet; the splitter sorts it out on show
            return
        i = self.indexOf(dock)
        others = [j for j in self._open() if j != i]
        if not others:
            return
        big = max(others, key=lambda j: sizes[j])
        target = list(sizes)
        strip = VerticalTab.WIDTH
        if shown:
            want = max(dock.narrowest(), self._docks[dock])
            take = min(max(0, want - sizes[i]), max(0, sizes[big] - MIN_MIDDLE))
            target[i] = sizes[i] + take
            target[big] = sizes[big] - take
            self._glide(sizes, target)
        else:
            if dock.width() > strip:  # it was just open: show the panel shrinking away
                sizes[i] = dock.width()
            target[big] = sizes[big] + max(0, sizes[i] - strip)
            target[i] = strip
            self._glide(sizes, target, closing=[dock])

    def _glide(self, start: list[int], end: list[int], closing=()) -> None:
        self._stop()
        if self.slide_ms <= 0 or not self.isVisible():
            self.setSizes(end)
            self._settle_mins()
            return
        # A panel can't normally be narrower than its contents need, so an opening dock
        # would jump straight to that width, wait for the slide to catch up, then grow the
        # rest. While sliding, let every dock go as narrow as its strip.
        for dock in self._docks:
            dock.setMinimumWidth(VerticalTab.WIDTH)
        # A closing dock keeps showing its panel as it narrows, and turns into its strip
        # when it lands.
        self._landing = list(closing)
        for dock in self._landing:
            dock.panel.setVisible(True)
            dock.tab.setVisible(False)
            dock.setMaximumWidth(16777215)
        self.setSizes(start)
        anim = QVariantAnimation(self)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setDuration(self.slide_ms)
        anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

        def step(t) -> None:
            t = float(t)
            sizes = [round(a + (b - a) * t) for a, b in zip(start, end, strict=True)]
            sizes[-1] = sum(end) - sum(sizes[:-1])  # no gaps from rounding
            self.setSizes(sizes)

        def done() -> None:
            self._anim = None
            self._land()
            self._settle_mins()
            self.setSizes(end)

        anim.valueChanged.connect(step)
        anim.finished.connect(done)
        self._anim = anim
        anim.start()

    def _land(self) -> None:
        """Closing docks that were gliding become their strips."""
        for dock in self._landing:
            if not dock.shown:
                dock._show(False)
        self._landing = []

    def _stop(self) -> None:
        """Cut a glide short where it is."""
        if self._anim is not None:
            self._anim.stop()
            self._anim = None
            self._land()
            self._settle_mins()
