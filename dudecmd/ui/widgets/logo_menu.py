"""The logo in the top bar, which is also the menu button.

On hover the logo lights up, streaks of light spiral into the hole, and the black hole
breathes, slowly: it swells, staying round, holds, then settles back, until the pointer
leaves. It stays alive while its menu is open. When the pointer leaves, the swell eases
back from wherever it is. With Reduce Motion on, only the glow changes. The hole is drawn a
bit larger here than in the app icon.

It paints itself straight onto the button in logical coordinates, so nothing is rounded to
whole pixels and nothing is rescaled at 125% or 150% scaling. Every value comes from the
time since the hover began, never from a frame count, so a late frame doesn't slow it.
Set DUDECMD_FRAME_STATS=1 to log how evenly the frames land and how long each takes.
"""

from __future__ import annotations

import logging
import math
import os
import time
from collections.abc import Callable

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QToolButton

from dudecmd.ui.icon import paint_icon

log = logging.getLogger(__name__)

EASE_S = 0.25  # how long the light takes to come up or go down
SETTLE_S = 0.6  # how long the swell takes to settle back after the pointer leaves
CYCLE_S = 13.5  # one breath, from still to its fullest and back
INFALL_PACE = 6.0 / 9.0  # the swirls keep their own speed, whatever the breath does
HOLE = 1.12  # the hole's size against the app icon's
SWELL = 0.5  # at its fullest breath the hole is half as big again

# The shape of one breath, as parts of CYCLE_S. They add up to 1; the rest is the pause.
INHALE = 0.40  # swells (ease in and out, cubic)
HOLD = 0.10  # stays full
EXHALE = 0.40  # settles (ease in and out, sine: a little softer than the swell)
REST = 1.0 - INHALE - HOLD - EXHALE  # stays still before the next one

MIN_HZ, MAX_HZ = 60, 120  # frame rate follows the screen, within these
EDGE, PAD_LEFT, PAD_RIGHT = 1, 3, 18  # #brandMenu's border and padding in style.qss


def _ease_cubic(x: float) -> float:
    return 4 * x**3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def _ease_sine(x: float) -> float:
    return -(math.cos(math.pi * x) - 1) / 2


def breath_curve(t: float) -> float:
    """How full the breath is (0..1) at `t` breaths: in, hold, out, rest."""
    t %= 1.0
    if t < INHALE:
        return _ease_cubic(t / INHALE)
    t -= INHALE
    if t < HOLD:
        return 1.0
    t -= HOLD
    if t < EXHALE:
        return 1.0 - _ease_sine(t / EXHALE)
    return 0.0


def inhale_phase(amount: float) -> float:
    """The point on the way in where the breath is this full, so a breath can pick up
    where an earlier one was settling back from, without a jump."""
    amount = max(0.0, min(1.0, amount))
    lo, hi = 0.0, INHALE
    for _ in range(30):
        mid = (lo + hi) / 2
        if breath_curve(mid) < amount:
            lo = mid
        else:
            hi = mid
    return hi


def frame_ms(refresh_hz: float) -> int:
    """One frame at the screen's refresh rate, kept between 60 and 120 a second."""
    hz = min(MAX_HZ, max(MIN_HZ, refresh_hz or MIN_HZ))
    return max(1, round(1000 / hz))


class FrameStats:
    """Debug only: frame intervals and paint times while the logo animates."""

    def __init__(self) -> None:
        self.gaps: list[float] = []
        self.paints: list[float] = []
        self._last = 0.0

    def frame(self, now: float) -> None:
        if self._last:
            self.gaps.append((now - self._last) * 1000)
        self._last = now

    def report(self) -> str:
        def line(name: str, xs: list[float]) -> str:
            if not xs:
                return f"{name}: none"
            s = sorted(xs)
            p95 = s[min(len(s) - 1, int(0.95 * len(s)))]
            return f"{name}: mean {sum(s) / len(s):.2f} p95 {p95:.2f} worst {s[-1]:.2f} ms"

        return f"{line('frames', self.gaps)}; {line('paint', self.paints)}"

    def reset(self) -> None:
        self.gaps.clear()
        self.paints.clear()
        self._last = 0.0


class LogoMenuButton(QToolButton):
    def __init__(self, size: int, still: Callable[[], bool], parent=None) -> None:
        super().__init__(parent)
        self._size = size
        self._still = still  # Reduce Motion, checked each time the pointer comes in
        self._hover = False
        self._menu_open = False
        self._still_now = False
        self._lit = 0.0
        self._breath = 0.0  # breaths so far in this hover
        self._swirl = 0.0  # seconds the swirls have turned
        self._swell = 0.0  # how full the hole is right now, 0..1
        self._settle_from = 0.0  # the swell when the pointer left
        self._settle_t = 0.0  # seconds since it left
        self._last = 0.0
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self.stats = FrameStats() if os.environ.get("DUDECMD_FRAME_STATS") == "1" else None
        self.setIconSize(QSize(size, size))  # sizes the button; the logo is painted
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    # -- what counts as hovered: the pointer, or the menu being open --
    def setMenu(self, menu) -> None:  # noqa: N802 - Qt override
        super().setMenu(menu)
        if menu is not None:
            menu.aboutToShow.connect(lambda: self._set_menu_open(True))
            menu.aboutToHide.connect(lambda: self._set_menu_open(False))

    def _set_menu_open(self, on: bool) -> None:
        self._menu_open = on
        self._changed(self._hover)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._changed(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._changed(False)
        super().leaveEvent(event)

    def _alive(self) -> bool:
        return self._hover or self._menu_open

    def _changed(self, hover: bool) -> None:
        was = self._alive()
        self._hover = hover
        now = self._alive()
        if now and not was:
            self._still_now = self._still()
            # Pick up from wherever an earlier breath was settling back.
            self._breath = inhale_phase(self._swell) if self._swell > 0 else 0.0
        elif was and not now:
            self._settle_from, self._settle_t = self._swell, 0.0
        if now != was:
            self._start()

    # -- the clock --
    def _start(self) -> None:
        if not self._timer.isActive():
            screen = self.screen()
            self._timer.setInterval(frame_ms(screen.refreshRate() if screen else 60))
            self._last = time.monotonic()
            if self.stats:
                self.stats.reset()
            self._timer.start()

    def _tick(self) -> None:
        now = time.monotonic()
        dt, self._last = min(0.1, now - self._last), now
        if self.stats:
            self.stats.frame(now)
        alive = self._alive()
        step = dt / EASE_S
        self._lit = min(1.0, self._lit + step) if alive else max(0.0, self._lit - step)
        if self._still_now:
            self._swell = 0.0
        elif alive:
            self._breath += dt / CYCLE_S
            self._swirl += dt * INFALL_PACE
            self._swell = breath_curve(self._breath)
        else:
            self._swirl += dt * INFALL_PACE
            self._settle_t += dt
            k = min(1.0, self._settle_t / SETTLE_S)
            self._swell = self._settle_from * (1 - k * k * (3 - 2 * k))
        self.update()
        if not alive and self._lit == 0.0 and self._swell == 0.0:
            self._timer.stop()
            self._breath = self._swirl = 0.0
            if self.stats:
                log.info("Logo animation: %s", self.stats.report())

    def is_animating(self) -> bool:
        return self._timer.isActive()

    # -- painting --
    def logo_rect(self) -> QRectF:
        """Where the logo sits: inside the button's edge and padding (style.qss,
        #brandMenu), left of the menu arrow, centered."""
        area = QRectF(self.rect()).adjusted(EDGE + PAD_LEFT, EDGE, -(EDGE + PAD_RIGHT), -EDGE)
        s = float(self._size)
        return QRectF(area.center().x() - s / 2, area.center().y() - s / 2, s, s)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        t0 = time.perf_counter() if self.stats else 0.0
        super().paintEvent(event)  # the hover box and the menu arrow; there's no icon
        p = QPainter(self)
        r = self.logo_rect()
        p.translate(r.topLeft())
        lit = self._lit * self._lit * (3 - 2 * self._lit)  # smooth in and out
        moving = not self._still_now and lit > 0.0
        paint_icon(
            p,
            r.width(),
            lit=lit,
            amount=self._swell,
            infall=self._swirl if moving else None,
            hole=HOLE,
            zoom=1.0,
            swell=SWELL,
        )
        p.end()
        if self.stats and self._timer.isActive():
            self.stats.paints.append((time.perf_counter() - t0) * 1000)
