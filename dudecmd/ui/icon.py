"""The app icon: the black hole from the loading screen, echoing sound.

A black event horizon with a thin bright photon ring, light bent over its top, and a
tilted accretion disk whose back half passes behind the hole and front half in front,
the same as on the splash screen. Sound waves ripple out on both sides. The tile version
is the window, taskbar, shortcut and installer icon; the tray version drops the tile and
colors the disk by state.
"""

from __future__ import annotations

import math
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

DISK = "#C9A8FF"  # the accretion disk's color in the app icon
BARS = DISK  # kept for callers that pass a state color
TILE = "#09070E"
GLOW = "#8A5CE0"
LIGHT = "#F1E6FF"
WAVE = "#9A6BE0"
HOLE_R = 46
TILT = -8  # degrees, as on the splash screen
# Sound waves: (radius, opacity, width) from the hole outward.
WAVES = ((92, 0.75, 6.0), (108, 0.45, 5.0))
WAVE_SPAN = 50  # degrees of each arc


def _color(hex_: str, alpha: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def _disk(p: QPainter, c: QPointF, s: float, color: str, front: bool, small: bool) -> None:
    """Half the accretion disk: the back (top) half or the front (bottom) half."""
    p.save()
    p.translate(c)
    p.rotate(TILT)
    start = 180 * 16 if front else 0
    bands = ((1.30, 1.0, 7.0), (1.65, 0.7, 5.0), (2.05, 0.38, 4.0))
    if small:
        bands = ((1.35, 1.0, 9.0), (1.9, 0.55, 7.0))
    for grow, alpha, width in bands:
        rx = HOLE_R * grow * s
        ry = rx * 0.2
        grad = QLinearGradient(QPointF(-rx, 0), QPointF(rx, 0))
        for pos, f in ((0.0, 0.25), (0.5, 1.0), (1.0, 0.25)):
            grad.setColorAt(pos, _color(LIGHT if grow < 1.5 else color, alpha * f))
        pen = QPen(grad, width * s)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(-rx, -ry, 2 * rx, 2 * ry), start, 180 * 16)
    p.restore()


# The hole's breath: how far it swells, and the ripples in its edge at the fullest
# (times around the edge, how far out, how fast they travel round).
SWELL = 0.12
RIPPLES = ((3, 0.075, 0.9), (5, 0.05, -1.5), (7, 0.035, 2.3))


def breath_amount(breath: float) -> float:
    """0 at the start and end of a breath, 1 at its fullest: an unhurried swell."""
    return math.sin(math.pi * (breath % 1.0)) ** 2


def _hole_path(c: QPointF, r: float, b: float, breath: float) -> QPainterPath:
    """The event horizon as a closed outline. Mid-breath it swells and its edge goes
    wavy, differently each breath, then settles back to a circle."""
    path = QPainterPath()
    if b <= 0.001:
        path.addEllipse(c, r, r)
        return path
    phase = breath % 1.0
    turn = math.floor(breath)  # each breath ripples its own way
    steps = 120
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        k = 1 + SWELL * b
        for n, (times, depth, speed) in enumerate(RIPPLES):
            offset = (turn * 2.39996 * (n + 1) + n * 1.7) % (2 * math.pi)
            k += b * depth * math.sin(times * a + offset + 2 * math.pi * speed * phase)
        pt = QPointF(c.x() + r * k * math.cos(a), c.y() + r * k * math.sin(a))
        if i:
            path.lineTo(pt)
        else:
            path.moveTo(pt)
    path.closeSubpath()
    return path


# Matter falling in on hover: how many streaks, how long one takes from the edge of the
# tile to the hole, and how many times it goes round on the way.
INFALL = 16
INFALL_S = 4.5
INFALL_TURNS = 1.4
SQUASH = 0.42  # they fall in the disk's plane, seen from just above it


def _infall(p: QPainter, c: QPointF, s: float, hr: float, t: float, amount: float, back: bool):
    """Streaks of light spiraling into the hole, faster as they near it. `back` draws
    the ones behind the hole (above it in the disk's plane), else the ones in front."""
    p.save()
    p.translate(c)
    p.rotate(TILT)
    far, near = 122.0, hr * 1.02
    for i in range(INFALL):
        start = (i * 2.39996) % (2 * math.pi)  # spread round evenly, never in step
        u0 = (t / INFALL_S + i / INFALL) % 1.0  # how far in, 0 at the edge, 1 gone
        trail = []
        for k in range(7):  # the streak: its head and a fading tail behind it
            u = u0 - k * 0.022
            if u < 0:
                break
            r = near + (far - near) * (1 - u) ** 1.6
            a = start + 2 * math.pi * INFALL_TURNS * u**1.8
            trail.append((u, QPointF(r * math.cos(a) * s, r * math.sin(a) * s * SQUASH)))
        if len(trail) < 2 or (trail[0][1].y() < 0) != back:
            continue
        fade = min(1.0, u0 / 0.25) * min(1.0, (1 - u0) / 0.12)  # in from nothing, out at the hole
        edge = hr * 1.06 * s  # it vanishes at the horizon: never drawn across the hole
        for k in range(len(trail) - 1):
            (u, a_pt), (_u, b_pt) = trail[k], trail[k + 1]
            if math.hypot(a_pt.x(), a_pt.y()) < edge or math.hypot(b_pt.x(), b_pt.y()) < edge:
                continue
            tail = 1 - k / (len(trail) - 1)
            color = LIGHT if u > 0.6 else DISK
            pen = QPen(_color(color, 0.9 * fade * tail * amount), (1.2 + 2.2 * u * tail) * s)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(a_pt, b_pt)
    p.restore()


def paint_icon(
    p: QPainter,
    size: float,
    *,
    tile: bool = True,
    bars: str = DISK,
    lit: float = 0.0,
    ripple: float | None = None,
    breath: float | None = None,
    hole: float = 1.0,
    infall: float | None = None,
) -> None:
    """Draw on a size x size canvas (256-unit design, scaled). `bars`: the disk color.

    For the menu button's hover: `lit` (0..1) brightens the glow; `ripple` (a phase, 0..1)
    fades the still sound waves into ones that ripple outward; `breath` (breaths so far:
    the fraction is how far into this one) makes the hole itself breathe instead: it
    swells unevenly, its edge going wavy, then settles back. The glow stays still.
    `hole` draws the hole and its glow larger (1.0 is the app icon) without the disk.
    `infall` (seconds) draws streaks of light spiraling in, as `lit` fades the waves out.
    """
    b = 0.0 if breath is None else breath_amount(breath) * lit
    hr = HOLE_R * hole
    s = size / 256.0
    small = size <= 24  # fewer, bolder strokes so it still reads at taskbar size
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QPointF(128 * s, 128 * s)
    p.setPen(Qt.PenStyle.NoPen)
    if tile:
        p.setBrush(QColor(TILE))
        p.drawRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 52 * s, 52 * s)
        haze = QRadialGradient(c, 118 * s)
        haze.setColorAt(0.0, _color("#5B2E9E", 0.6))
        haze.setColorAt(0.5, _color("#3A1C6B", 0.3))
        haze.setColorAt(1.0, _color(TILE, 0.0))
        p.setBrush(haze)
        p.drawRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 52 * s, 52 * s)

    # Sound waves on both sides.
    if not small:
        quiet = ripple is not None or infall is not None  # the waves give way
        waves = [(r, a * (1 - lit if quiet else 1), w) for r, a, w in WAVES]
        if ripple is not None:
            for k in range(3):  # three rings, a third of a cycle apart
                u = (ripple + k / 3) % 1.0
                fade = math.sin(math.pi * u) ** 1.5
                waves.append((80 + 36 * u, 0.85 * fade * lit, 6.0 - 2.0 * u))
        for r, alpha, width in waves:
            pen = QPen(_color(WAVE, alpha))
            pen.setWidthF(width * s)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            box = QRectF(c.x() - r * s, c.y() - r * s, 2 * r * s, 2 * r * s)
            for mid in (0, 180):  # right, left
                p.drawArc(box, int((mid - WAVE_SPAN / 2) * 16), int(WAVE_SPAN * 16))

    # Glow around the hole, kept inside the tile.
    p.save()
    if tile:
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 52 * s, 52 * s)
        p.setClipPath(clip)
    p.setPen(Qt.PenStyle.NoPen)
    gr = hr * 2.2 * s
    glow = QRadialGradient(c, gr)
    glow.setColorAt(0.35, _color(GLOW, 0.7 + 0.3 * lit))
    glow.setColorAt(1.0, _color(GLOW, 0.0))
    p.setBrush(glow)
    p.drawEllipse(c, gr, gr)
    p.restore()

    _disk(p, c, s, bars, front=False, small=small)
    if infall is not None and lit > 0:
        _infall(p, c, s, hr, infall, lit, back=True)
    # Light bent over the top of the hole.
    for width, alpha, grow in ((10, 0.25, 1.22), (4, 0.75, 1.13)):
        r = hr * (grow + SWELL * b) * s
        pen = QPen(_color(LIGHT, alpha), (width + (3 if small else 0)) * s)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), 20 * 16, 140 * 16)
    # Event horizon with its photon ring.
    p.setPen(QPen(_color(LIGHT, 0.95), (4 if small else 2.6) * s))
    p.setBrush(QColor("#000000"))
    p.drawPath(_hole_path(c, hr * s, b, breath or 0.0))
    _disk(p, c, s, bars, front=True, small=small)
    if infall is not None and lit > 0:
        _infall(p, c, s, hr, infall, lit, back=False)


def icon_pixmap(
    size: int,
    *,
    tile: bool = True,
    bars: str = DISK,
    lit: float = 0.0,
    ripple: float | None = None,
    breath: float | None = None,
    hole: float = 1.0,
    infall: float | None = None,
) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    paint_icon(
        p,
        size,
        tile=tile,
        bars=bars,
        lit=lit,
        ripple=ripple,
        breath=breath,
        hole=hole,
        infall=infall,
    )
    p.end()
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(icon_pixmap(size))
    return icon


@lru_cache(maxsize=16)  # a handful of state colors, drawn once each
def tray_icon(bars: str) -> QIcon:
    icon = QIcon()
    for size in (16, 20, 24, 32, 64):
        icon.addPixmap(icon_pixmap(size, tile=False, bars=bars))
    return icon
