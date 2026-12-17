"""Is the ship in scanning mode? The HUD says so.

Left of the crosshair, the HUD shows two short words, one above the other: the flight
mode on top (SCM or NAV) and the operator mode under it (SCN while scanning, GUN, MIS,
and so on). The screen reader counts a scan only while the lower word reads SCN, so a
number on screen while you're on foot, or in another mode, never shows as a scan.

The two words are read as letters only, each on its own. SCM on top is never taken for
SCN: only the word under SCM or NAV counts.

Where it looks: the label moves with your head and differs a little from ship to ship,
so it's searched for across the middle of the window (AREA). The screen reader then
reads a small box around it, and searches the whole area again whenever the box comes
up empty.

The backup: in scanning mode the HUD also shows the scan angle (90°, 45°, 22°, 11°, 5°
or 2°) under a fan-shaped icon, below and right of the label. While the label reads
SCN, the reader keeps track of where that angle is. If the label then can't be read (a
bright sky behind it), scanning mode lasts as long as an angle still shows in that spot,
whichever angle it is. The angle never starts scanning mode on its own: the same numbers
turn up elsewhere on the HUD, and its degree sign doesn't read reliably. The pitch
ladder right of it has numbers too, but smaller, and they're never taken for it.
"""

from __future__ import annotations

from dataclasses import dataclass

# (left, top, width, height) as fractions of the game window: wide, since looking around
# moves the HUD.
AREA = (0.15, 0.10, 0.70, 0.60)
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
FLIGHT = frozenset({"SCM", "NAV"})  # the upper word
SCANNING = "SCN"  # the lower word, in scanning mode
WORD_SHAPE = 4.0  # wider than this many times its height: not a label word
SURE = 0.6  # less sure than this of a word: ignore it
# The lower word: its top this many heights below the upper word's top, its left edge
# within this many heights of the upper word's, and about the same size.
BELOW = (0.4, 2.5)
LINED_UP = 1.0
SAME_SIZE = (0.6, 1.6)
ANGLES = frozenset({"90", "45", "22", "11", "5", "2"})
DEGREE_READS = "°º%089o"  # the degree sign reads as any of these, or not at all
# The angle's digits are about as tall as a label word: from this many times its height
# to this many. The pitch ladder's numbers next to it are smaller (0.5 to 0.75).
ANGLE_SIZE = (0.8, 1.3)
# Once its spot is known, the angle's center stays within this many of its heights. The
# pitch ladder's nearest number is about two away.
ANGLE_NEAR = 1.5
# Where the angle sits from the label's top left, in the label's word heights: this far
# right and this far down.
ANGLE_RIGHT = (2.0, 22.0)
ANGLE_DOWN = (1.0, 12.0)


@dataclass
class Label:
    box: tuple[int, int, int, int]  # both words together, in the picture's pixels
    mode: str  # the lower word: "SCN", "GUN", "MIS" and so on
    word_h: int = 0  # one word's height, in the picture's pixels

    def angle_area(self) -> tuple[int, int, int, int]:
        """Where the scan angle can be, from the label: (x, y, w, h), picture pixels."""
        x, y, _w, _h = self.box
        h = self.word_h or self.box[3] // 2
        left, top = x + ANGLE_RIGHT[0] * h, y + ANGLE_DOWN[0] * h
        right, bottom = x + ANGLE_RIGHT[1] * h, y + ANGLE_DOWN[1] * h
        return (round(left), round(top), round(right - left), round(bottom - top))


def find_label(engine, image, side: int = 1920) -> Label | None:
    """The flight mode label in a picture, or None. A picture with more than one pair
    of stacked words gives the one in scanning mode, if any."""
    boxes = [b for b in engine.find(image, side) if b[2] <= WORD_SHAPE * b[3]]
    if not boxes:
        return None
    lines = engine.read_lines([image[y : y + h, x : x + w] for x, y, w, h in boxes], LETTERS)
    words = [
        (box, line.text.strip())
        for box, line in zip(boxes, lines, strict=False)
        if line.score >= SURE and 2 <= len(line.text.strip()) <= 4
    ]
    found = None
    for top, upper in words:
        if upper not in FLIGHT:
            continue
        for low, lower in words:
            if low is top or not _stacked(top, low):
                continue
            label = Label(_union(top, low), lower, max(top[3], low[3]))
            if lower == SCANNING:
                return label
            found = found or label
    return found


def angle_of(text: str) -> str | None:
    """The scan angle a read says ("90" from "90°", "90%" or "900"), or None."""
    t = text.strip()
    if t in ANGLES:
        return t
    if len(t) >= 2 and t[-1] in DEGREE_READS and t[:-1] in ANGLES:
        return t[:-1]
    return None


def find_angle(
    engine, image, height: float, near: tuple[float, float] | None = None, side: int = 1920
) -> tuple[int, int, int, int] | None:
    """The box of the scan angle in a picture, or None: a short line that reads as one
    of the angles, about `height` tall (a label word's height, or the angle's own). It's
    read with every character allowed, so "-5" on the pitch ladder isn't taken for 5°,
    and the ladder's numbers are too small anyway. Given `near`, the angle's last center
    in this picture's pixels: the nearest one close to it. Otherwise: the surest."""
    low, high = ANGLE_SIZE[0] * height, ANGLE_SIZE[1] * height
    boxes = [
        b for b in engine.find(image, side) if b[2] <= WORD_SHAPE * b[3] and low <= b[3] <= high
    ]
    if near is not None:
        reach = ANGLE_NEAR * height
        boxes = [b for b in boxes if max(_off(b, near)) <= reach]
    if not boxes:
        return None
    lines = engine.read_lines([image[y : y + h, x : x + w] for x, y, w, h in boxes], None)
    found = [
        (line.score, box)
        for box, line in zip(boxes, lines, strict=False)
        if line.score >= SURE and angle_of(line.text)
    ]
    if not found:
        return None
    if near is not None:
        return min(found, key=lambda f: sum(_off(f[1], near)))[1]
    return max(found, key=lambda f: f[0])[1]


def _off(box, point) -> tuple[float, float]:
    """How far (px) a box's center is from a point, across and down."""
    x, y, w, h = box
    return abs(x + w / 2 - point[0]), abs(y + h / 2 - point[1])


def _stacked(top, low) -> bool:
    tx, ty, _tw, th = top
    lx, ly, _lw, lh = low
    h = max(th, lh)
    return (
        BELOW[0] * h <= ly - ty <= BELOW[1] * h
        and abs(lx - tx) <= LINED_UP * h
        and SAME_SIZE[0] <= lh / th <= SAME_SIZE[1]
    )


def _union(a, b) -> tuple[int, int, int, int]:
    left, top = min(a[0], b[0]), min(a[1], b[1])
    right, bottom = max(a[0] + a[2], b[0] + b[2]), max(a[1] + a[3], b[1] + b[3])
    return (left, top, right - left, bottom - top)
