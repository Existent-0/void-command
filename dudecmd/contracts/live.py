"""The game log, live, into the contract store (spec 3.4, D1).

The caller polls every 250 ms (Tailer.POLL_MS). Each poll reads only what's new, never
holds the file open, and never writes to the log folder. When the game starts a new log
(a new session), the reader starts over; contracts stay, and the game announces the ones
still held again at login.

A pattern that should have matched by now but hasn't is recorded as a quiet warning
(`warnings`) for Diagnostics, never an error.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from dudecmd.contracts.board import from_log
from dudecmd.contracts.gamedata import GameData
from dudecmd.contracts.model import ContractStore
from dudecmd.gamelog import ContractTracker, Parser, Tailer

log = logging.getLogger(__name__)
LOG_NAME = "Game.log"


def game_data_for(channel: str | Path | None, cache_root: Path | None = None) -> GameData:
    """Patterns and names from the importer's cached global.ini for this channel."""
    from dudecmd.importer.channel import default_cache_root
    from dudecmd.importer.localization import parse_global_ini

    if not channel:
        return GameData.empty()
    ini = (cache_root or default_cache_root()) / Path(channel).name / "global.ini"
    try:
        return GameData.from_ini(parse_global_ini(ini.read_bytes()))
    except OSError:
        return GameData.empty()


class LogWatch:
    def __init__(
        self,
        channel: str | Path,
        store: ContractStore,
        game: GameData,
        on_change: Callable[[], None] = lambda: None,
    ) -> None:
        self.store = store
        self.game = game
        self.on_change = on_change
        self.parser = Parser()
        self.tracker = ContractTracker()
        self.warnings: list[str] = []
        self.tailer = Tailer(
            Path(channel) / LOG_NAME, self._lines, on_new_session=self._new_session
        )

    def poll(self) -> int:
        return self.tailer.poll()

    def _new_session(self) -> None:
        self.parser.reset()
        self.tracker = ContractTracker()

    def _lines(self, lines: list[str]) -> None:
        changed = False
        for event in self.parser.feed_all(lines):
            logged = self.tracker.feed(event)
            if logged is not None and logged.mission_id:
                from_log(self.store, logged, self.game)
                changed = True
        for name in self.parser.missing():
            if name not in self.warnings:
                self.warnings.append(name)
                log.warning("Game.log: no %s line yet; the game may have changed it.", name)
        if changed:
            try:
                self.store.save()
            except OSError as exc:
                log.warning("Couldn't save contracts: %s", exc)
            self.on_change()
