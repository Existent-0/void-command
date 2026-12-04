"""Scrolling a page never changes a box you happen to pass over.

Inside a scrolling page, a dropdown, number box, slider or small list only takes the mouse
wheel once you've clicked into it. Until then the wheel scrolls the page, as you'd expect.
Lists and tables that aren't inside a scrolling page scroll as normal.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QAbstractSlider,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QScrollArea,
    QScrollBar,
    QWidget,
)

_TAKERS = (QComboBox, QAbstractSpinBox, QAbstractSlider, QAbstractScrollArea)


def _taker(w: QWidget | None) -> QWidget | None:
    """The wheel-using widget the event is for: the box itself, or the list whose
    viewport (or a widget inside it) is under the mouse."""
    while w is not None:
        if isinstance(w, QScrollBar):
            return None  # a scrollbar is always fair game
        if isinstance(w, _TAKERS):
            return w
        w = w.parentWidget()
    return None


def _page(w: QWidget) -> QScrollArea | None:
    """The scrolling page w sits in, if that page can scroll."""
    p = w.parentWidget()
    while p is not None:
        if isinstance(p, QScrollArea) and p is not w:
            bar = p.verticalScrollBar()
            if bar.maximum() > bar.minimum():
                return p
        p = p.parentWidget()
    return None


def _engaged(w: QWidget) -> bool:
    """Clicked into (has keyboard focus, itself or something inside it)."""
    f = QApplication.focusWidget()
    return f is not None and (f is w or w.isAncestorOf(f))


class WheelGuard(QObject):
    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        if event.type() != QEvent.Type.Wheel or not isinstance(obj, QWidget):
            return False
        w = _taker(obj)
        if w is None:
            return False
        page = _page(w)
        if page is None or w.window() is not page.window() or _engaged(w):
            return False  # an open dropdown's list is its own window: it scrolls as usual
        # Scroll the page instead, by the same amount it would have scrolled itself.
        bar = page.verticalScrollBar()
        steps = event.angleDelta().y() / 120
        if not steps:
            return True
        lines = QApplication.wheelScrollLines()
        bar.setValue(bar.value() - round(steps * lines * bar.singleStep()))
        return True


def install(app: QApplication) -> None:
    """Once per app."""
    if getattr(app, "_wheel_guard", None) is None:
        app._wheel_guard = WheelGuard(app)
        app.installEventFilter(app._wheel_guard)
