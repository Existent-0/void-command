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


@dataclass
class Label:
    box: tuple[int, int, int, int]  # both words together, in the picture's pixels
    mode: str  # the lower word: "SCN", "GUN", "MIS" and so on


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
            label = Label(_union(top, low), lower)
            if lower == SCANNING:
                return label
            found = found or label
    return found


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
