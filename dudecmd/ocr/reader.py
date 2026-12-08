"""The screen reader: runs only while it's turned on (Settings › Screen Reading) and only
reads while Star Citizen is the active window.

One background thread. Each pass grabs the game window, finds the short lines of text
(numbers, not sentences), reads them as numbers, and passes the mining scan value to
`on_scan`. The game shows one scan at a time; if more than one number fits, the biggest
text on screen wins. Turned off, it stops the thread and lets the models go.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from dudecmd import system
from dudecmd.ocr import signatures

log = logging.getLogger(__name__)

PASS_EVERY_S = 1.0  # rest between passes while the game is in front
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
            self._stop.wait(PASS_EVERY_S if read else IDLE_CHECK_S)

    def read_once(self) -> bool:
        """One pass. False when there was nothing to read (the game isn't in front)."""
        grabbed = system.grab_game_window(tuple(self.hide()))
        if grabbed is None:
            return False
        image, _origin = grabbed
        t = time.perf_counter()
        scan = self.scan_in(image)
        self.last_pass_ms = (time.perf_counter() - t) * 1000
        self.passes += 1
        if scan is not None:
            before, when = self._last
            if scan.value != before or time.monotonic() - when >= REPEAT_S:
                self._last = (scan.value, time.monotonic())
                self.on_scan(scan)
        return True

    def scan_in(self, image) -> signatures.Scan | None:
        """The scan value on screen, or None. If more than one number is a real scan
        value, the tallest text wins (then the surest read)."""
        from dudecmd.ocr.engine import NUMBERS

        boxes = [b for b in self._engine.find(image, FINDER_SIDE) if b[2] <= NUMBER_SHAPE * b[3]]
        if not boxes:
            return None
        crops = [image[y : y + h, x : x + w] for x, y, w, h in boxes]
        lines = self._engine.read_lines(crops, NUMBERS)
        best: tuple[float, float, int] | None = None
        for (_x, _y, _w, h), line in zip(boxes, lines, strict=False):
            if line.score < SURE:
                continue
            for value in signatures.numbers_in(line.text):
                if signatures.identify(value) and (best is None or (h, line.score) > best[:2]):
                    best = (h, line.score, value)
        if best is None:
            return None
        return signatures.Scan(best[2], tuple(signatures.identify(best[2])))
