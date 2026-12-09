"""The logo in the top bar, which is also the menu button.

On hover the logo lights up, streaks of light spiral into the hole, and the black hole
breathes, slowly: it swells unevenly, its
edge going wavy, then settles back to a circle, a little differently each time, until the
pointer leaves. With Reduce Motion on, only the glow changes. The hole is drawn a bit
larger here than in the app icon.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QToolButton

from dudecmd.ui.icon import icon_pixmap

FRAME_MS = 33  # about 30 frames a second
EASE_S = 0.25  # how long the light takes to come up or go down
CYCLE_S = 9.0  # one breath, from still to its fullest and back
PACE = 6.0 / CYCLE_S  # the swirls slow down with it
HOLE = 1.12  # the hole's size against the app icon's
SWELL = 0.5  # at its fullest breath the hole is half as big again


class LogoMenuButton(QToolButton):
    def __init__(self, size: int, still: Callable[[], bool], parent=None) -> None:
        super().__init__(parent)
        self._size = size
        self._still = still  # Reduce Motion, checked each time the pointer comes in
        self._hover = False
        self._still_now = False
        self._lit = 0.0
        self._phase = 0.0
        self._last = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self._tick)
        self.setIconSize(QSize(size, size))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._draw()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self._still_now = self._still()
        self._start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self._start()
        super().leaveEvent(event)

    def _start(self) -> None:
        if not self._timer.isActive():
            self._last = time.monotonic()
            self._timer.start()

    def _tick(self) -> None:
        now = time.monotonic()
        dt, self._last = now - self._last, now
        step = dt / EASE_S
        self._lit = min(1.0, self._lit + step) if self._hover else max(0.0, self._lit - step)
        self._phase += dt / CYCLE_S  # breaths so far: each ripples its own way
        self._draw()
        if not self._hover and self._lit == 0.0:
            self._timer.stop()
            self._phase = 0.0

    def _draw(self) -> None:
        dpr = self.devicePixelRatioF() or 1.0
        lit = self._lit * self._lit * (3 - 2 * self._lit)  # smooth in and out
        pm = icon_pixmap(
            int(self._size * dpr),
            lit=lit,
            breath=None if self._still_now or lit == 0.0 else self._phase,
            infall=None if self._still_now else self._phase * CYCLE_S * PACE,
            hole=HOLE,
            zoom=1.0,
            swell=SWELL,
        )
        pm.setDevicePixelRatio(dpr)
        self.setIcon(QIcon(pm))
