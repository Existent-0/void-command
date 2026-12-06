"""The main window's shared pieces: panel headings, the live status pill in the top bar,
and the small widgets it's made of. Sizes come from widgets/metrics.py."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QWidget

from dudecmd.ui.widgets import metrics
from dudecmd.ui.widgets.common import PALETTE, Dot, label


class PaneHead(QFrame):
    """A panel's heading row: 48 px, a hairline under it, content 16 px from the edge.
    With a title it shows it (Saira, like every panel heading); add widgets with add()."""

    def __init__(self, title: str = "", parent=None, *, height: int = metrics.HEAD) -> None:
        super().__init__(parent)
        self.setObjectName("paneHead")
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(metrics.PAD, 0, metrics.PAD, 0)
        self.lay.setSpacing(metrics.GAP)
        self.title = label(title, "dockTitle") if title else None
        if self.title is not None:
            self.lay.addWidget(self.title)

    def add(self, w: QWidget, stretch: int = 0) -> QWidget:
        self.lay.addWidget(w, stretch, Qt.AlignmentFlag.AlignVCenter)
        return w

    def stretch(self) -> None:
        self.lay.addStretch(1)


class ElidedLabel(QLabel):
    """One line of text that ends in … when there isn't room, instead of widening its
    parent. The full text is the tooltip."""

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(parent)
        self._full = ""
        # As wide as the text, and no wider; it gives way (with …) when room runs out.
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802
        self._full = text
        self.setToolTip(text)
        self.updateGeometry()
        self._fit()

    def full_text(self) -> str:
        return self._full

    def text(self) -> str:  # noqa: D102 - tests and callers want the whole line
        return self._full

    def sizeHint(self) -> QSize:  # noqa: N802
        fm = self.fontMetrics()
        return QSize(fm.horizontalAdvance(self._full) + 2, fm.height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.fontMetrics().horizontalAdvance("…") * 4, self.fontMetrics().height())

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        shown = self.fontMetrics().elidedText(
            self._full, Qt.TextElideMode.ElideRight, max(0, self.width())
        )
        QLabel.setText(self, shown)


class KeyCap(QWidget):
    """A key drawn as a keycap ("Caps Lock"), the same look as in the lists."""

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(parent)
        self._text = text
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_text(self, text: str) -> None:
        self._text = text
        self.updateGeometry()
        self.update()

    def text(self) -> str:
        return self._text

    def sizeHint(self) -> QSize:  # noqa: N802
        from dudecmd.ui.widgets.rows import keys_width

        w = round(keys_width(self._text, self.font(), plain=True)) if self._text else 0
        return QSize(w + 2, 22)

    def paintEvent(self, _event) -> None:  # noqa: N802
        from dudecmd.ui.widgets.rows import paint_keys

        p = QPainter(self)
        paint_keys(p, QRectF(0, 0, self.width(), self.height()), self._text, self.font(), True)
        p.end()


class MicBars(QWidget):
    """Four small bars that follow the microphone while it's listening, and lie flat
    otherwise. Only polls while live, so it costs nothing at rest."""

    BARS = 4

    def __init__(self, getter: Callable[[], float], parent=None) -> None:
        super().__init__(parent)
        self.getter = getter
        self.setFixedSize(4 * self.BARS + 2 * (self.BARS - 1), 14)
        self._levels = [0.0] * self.BARS
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._tick)
        self._n = 0

    def set_live(self, on: bool) -> None:
        if on:
            self._timer.start()
        else:
            self._timer.stop()
            self._levels = [0.0] * self.BARS
            self.update()

    def _tick(self) -> None:
        import math

        try:
            level = float(self.getter() or 0.0)
        except Exception:
            level = 0.0
        db = 20 * math.log10(max(level, 1e-5))
        v = max(0.0, min(1.0, (db + 60) / 50))
        self._n += 1
        shape = (0.55, 1.0, 0.75, 0.4)
        wob = (0.85, 1.0, 0.9, 1.0) if self._n % 2 else (1.0, 0.85, 1.0, 0.9)
        self._levels = [v * s * w for s, w in zip(shape, wob, strict=True)]
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        live = self._timer.isActive()
        p.setBrush(QColor(PALETTE["success"] if live else PALETTE.get("faint", PALETTE["border"])))
        h = self.height()
        for i, v in enumerate(self._levels):
            bh = max(2.0, round(2 + v * (h - 2)))
            p.drawRoundedRect(QRectF(i * 6, h - bh, 4, bh), 1, 1)
        p.end()


class LivePill(QFrame):
    """The middle of the top bar: what the app is doing now, the push-to-talk key, the
    microphone, and the last command it heard."""

    def __init__(self, level: Callable[[], float], parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("livePill")
        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 0, 14, 0)
        h.setSpacing(metrics.GAP)
        self.dot = Dot(PALETTE["muted"], 7)
        self.state_label = QLabel("Idle")
        self.state_label.setObjectName("liveState")
        self.key = KeyCap()
        self.bars = MicBars(level)
        self.divider = QFrame()
        self.divider.setObjectName("liveDivider")
        self.divider.setFixedSize(1, 14)
        self.last_label = ElidedLabel("")
        self.last_label.setObjectName("liveLast")
        self.latency_label = QLabel("")
        self.latency_label.setObjectName("liveLatency")
        for w in (self.dot, self.state_label, self.key, self.bars, self.divider):
            h.addWidget(w, 0, Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(self.last_label, 0, Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(self.latency_label, 0, Qt.AlignmentFlag.AlignVCenter)
        self._has_last = False
        self.show_last(False)

    def show_last(self, on: bool) -> None:
        self._has_last = on
        self.divider.setVisible(on)
        self.last_label.setVisible(on)
        self.latency_label.setVisible(on and bool(self.latency_label.text()))

    def set_last(self, heard: str, command: str, latency: str = "") -> None:
        self.last_label.setText(f"Last: “{heard}” → {command}")
        self.latency_label.setText(f"· {latency}" if latency else "")
        self.show_last(True)

    def sizeHint(self) -> QSize:  # noqa: N802
        s = super().sizeHint()
        fm = QFontMetrics(self.font())
        return QSize(min(s.width(), fm.horizontalAdvance("x") * 90), 32)
