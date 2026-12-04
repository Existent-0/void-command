"""A big, clickable choice: a title and a description. Used for picking how you talk to
Void Command (Push-to-Talk, Open Mic or Voice Activated). Only one in a group is on.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from dudecmd.ui.widgets.common import PALETTE, label


class _Dot(QWidget):
    """A radio dot that follows its card: a ring, filled when the card is picked."""

    def __init__(self, card: QPushButton) -> None:
        super().__init__(card)
        self.card = card
        self.setFixedSize(18, 18)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.card.isChecked()
        ring = QColor(PALETTE["accent_light"] if on else PALETTE["muted"])
        p.setPen(QPen(ring, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(1.5, 1.5, 15, 15))
        if on:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ring)
            p.drawEllipse(QRectF(5, 5, 8, 8))
        p.end()


class ModeCard(QPushButton):
    def __init__(self, title: str, text: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("modeCard")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 9, 14, 10)
        lay.setSpacing(10)
        self.dot = _Dot(self)
        lay.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.title = label(title, "modeTitle")
        self.text = label(text, "modeText", wrap=True)
        for w in (self.title, self.text):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            col.addWidget(w)
        col.addStretch(1)
        self.col = col
        lay.addLayout(col, 1)
        self.setAccessibleName(title)
        self.setAccessibleDescription(text)
        self.toggled.connect(self._picked)

    def add_extra(self, widget: QWidget) -> None:
        """A control of the card's own, under the description (clicks reach it)."""
        self.col.insertWidget(self.col.count() - 1, widget)

    def _picked(self, _on: bool) -> None:
        self.dot.update()
        # The description brightens on the picked card; labels need a nudge to restyle.
        self.text.style().unpolish(self.text)
        self.text.style().polish(self.text)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.layout().sizeHint()

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return self.layout().minimumSize()

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, w: int) -> int:  # noqa: N802
        return self.layout().totalHeightForWidth(w)
