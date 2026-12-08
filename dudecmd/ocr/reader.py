"""The screen reader: runs only while it's turned on (Settings › Screen Reading) and only
reads while Star Citizen is the active window.

One background thread. Each pass grabs part of the game window, finds the short lines of
text (numbers, not sentences), reads them as numbers, and passes the mining scan value to
`on_scan`. Turned off, it stops the thread and lets the models go.

Where it looks: the game shows the scan value in the middle of the top half of the
screen, in yellow. The reader searches that part of the window (SEARCH_AREA). Once it
finds a value it locks on to a small box around it and reads just that, more often; if
the box has nothing in it, every other pass searches the whole area again, so a scan
somewhere new is still found. After a while with no scan at all it lets go of the lock.

The game shows one scan at a time. If more than one number fits, yellow text wins, then
the tallest.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from dudecmd import system
from dudecmd.ocr import signatures

log = logging.getLogger(__name__)

# (left, top, width, height) as fractions of the game window: the middle third across, the
# top half down, and a little past it in case the value sits on the line.
SEARCH_AREA = (0.30, 0.02, 0.40, 0.58)
SEARCH_EVERY_S = 1.0  # rest between passes while searching (a search pass is ~0.4 s)
LOCKED_EVERY_S = 0.25  # and while locked on: the box is small, so this is cheap
LET_GO_S = 30.0  # no scan in this long: drop the lock
LOCK_PAD = (3.0, 2.0)  # the lock box: the value's width and height times this on each side
LOCK_MIN_PX = (160, 60)  # but at least this much on each side
IDLE_CHECK_S = 0.5  # how often it looks whether the game is in front again
FINDER_SIDE = 1920  # the finder's picture size; small HUD numbers need the detail
NUMBER_SHAPE = 6.0  # wider than this many times its height: a sentence, not a value
SURE = 0.6  # less sure than this of a read: ignore it
REPEAT_S = 2.0  # the same result again after this long, so the overlay stays up

MISSING = "Screen reading can't start: its files are missing. Reinstall Void Command."


class ScreenReader:
    def __init__(
        self,
        on_scan: Callable[[signatures.Scan], None],
        hide: Callable[[], tuple[int, ...]] = tuple,
        on_problem: Callable[[str], None] | None = None,
        engine=None,
    ) -> None:
        self.on_scan = on_scan
        self.hide = hide  # the overlays' window ids, painted over before reading
        self.on_problem = on_problem or (lambda _text: None)
        self._engine = engine
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last: tuple[int, float] = (0, 0.0)
        self.lock: tuple[float, float, float, float] | None = None  # fractions of the window
        self._seen = 0.0  # when it last found a scan
        self._search_next = False  # a locked pass found nothing: search the next one
        self._wait = SEARCH_EVERY_S
        self.passes = 0
        self.last_pass_ms = 0.0

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> bool:
        from dudecmd.ocr import engine

        if self._engine is None:
            if not engine.installed():
                self.on_problem(MISSING)
                return False
            self._engine = engine.Ocr(threads=engine.default_threads())
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="screen-reader", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._thread = None
        self._engine = None  # the models go with it

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                read = self.read_once()
            except Exception:  # never take the app down over one bad picture
                log.exception("Screen reading pass failed")
                read = False
            self._stop.wait(self._wait if read else IDLE_CHECK_S)

    def read_once(self) -> bool:
        """One pass. False when there was nothing to read (the game isn't in front)."""
        locked = self.lock is not None and not self._search_next
        area = self.lock if locked else SEARCH_AREA
        grabbed = system.grab_game_window(tuple(self.hide()), area)
        if grabbed is None:
            return False
        image, _origin, size = grabbed
        t = time.perf_counter()
        found = self.scan_in(image)
        self.last_pass_ms = (time.perf_counter() - t) * 1000
        self.passes += 1
        now = time.monotonic()
        if found is None:
            if self.lock is not None and now - self._seen > LET_GO_S:
                self.lock = None
            # Locked and nothing there: look over the whole area next time, then back.
            self._search_next = self.lock is not None and locked
            self._wait = LOCKED_EVERY_S if self.lock is not None else SEARCH_EVERY_S
            return True
        scan, box = found
        self.lock = _lock_around(box, area, size)
        self._seen, self._search_next, self._wait = now, False, LOCKED_EVERY_S
        before, when = self._last
        if scan.value != before or now - when >= REPEAT_S:
            self._last = (scan.value, now)
            self.on_scan(scan)
        return True

    def scan_in(self, image):
        """(the scan value in a picture, where it is), or None. If more than one number is
        a real scan value, yellow text wins, then the tallest, then the surest read."""
        from dudecmd.ocr.engine import NUMBERS

        boxes = [b for b in self._engine.find(image, FINDER_SIDE) if b[2] <= NUMBER_SHAPE * b[3]]
        if not boxes:
            return None
        crops = [image[y : y + h, x : x + w] for x, y, w, h in boxes]
        lines = self._engine.read_lines(crops, NUMBERS)
        best = None
        for box, crop, line in zip(boxes, crops, lines, strict=False):
            if line.score < SURE:
                continue
            for value in signatures.numbers_in(line.text):
                if not signatures.identify(value):
                    continue
                rank = (_yellow(crop), box[3], line.score)
                if best is None or rank > best[0]:
                    best = (rank, value, box)
        if best is None:
            return None
        _rank, value, box = best
        return signatures.Scan(value, tuple(signatures.identify(value))), box


def _yellow(crop) -> bool:
    """Is the text in this crop yellow? Its brightest pixels are the letters."""
    import numpy as np

    px = crop.reshape(-1, 3).astype(np.int16)
    if not len(px):
        return False
    bright = px[px.sum(axis=1) >= np.percentile(px.sum(axis=1), 85)]
    r, g, b = bright.mean(axis=0)
    return bool(min(r, g) - b > 40 and r > 120 and g > 100)


def _lock_around(box, area, size) -> tuple[float, float, float, float]:
    """A box around where the value was, as fractions of the window."""
    full_w, full_h = size
    x, y, w, h = box
    # Where the grabbed area started in the window, the same way the grab worked it out.
    x += max(0, min(full_w - 1, round(area[0] * full_w)))
    y += max(0, min(full_h - 1, round(area[1] * full_h)))
    pad_x = max(LOCK_MIN_PX[0], LOCK_PAD[0] * w)
    pad_y = max(LOCK_MIN_PX[1], LOCK_PAD[1] * h)
    left, top = max(0.0, x - pad_x), max(0.0, y - pad_y)
    right, bottom = min(full_w, x + w + pad_x), min(full_h, y + h + pad_y)
    return (left / full_w, top / full_h, (right - left) / full_w, (bottom - top) / full_h)
