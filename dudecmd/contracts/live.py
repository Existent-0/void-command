"""The game log, live, into the contract store (spec 3.4, D1).

The caller polls every 250 ms (Tailer.POLL_MS). Each poll reads only what's new, never
holds the file open, and never writes to the log folder. When the game starts a new log
(a new session), the reader starts over; contracts stay, and the game announces the ones
still held again at login.

A pattern that should have matched by now but hasn't is recorded as a quiet warning
(`warnings`) for Diagnostics, never an error.

Contracts dropped while the game wasn't being read: at login the game announces every
contract still held, all at once (in 79 of 79 sessions of real logs, within 4 ms of the
session's first "Contract Accepted"). A contract from an earlier session that isn't in that
burst almost never turns up again (322 of 328). So once the burst is SETTLE_S old, a
contract from the log that this session hasn't mentioned goes to the history as "gone".
Contracts the player added by hand are never touched.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dudecmd.contracts.board import from_log
from dudecmd.contracts.gamedata import GameData
from dudecmd.contracts.model import ContractStore
from dudecmd.gamelog import ContractTracker, Parser, Tailer
from dudecmd.gamelog.places import system_of

log = logging.getLogger(__name__)
LOG_NAME = "Game.log"
SETTLE_S = 60  # after the login burst, held contracts not in it are gone
# Holding nothing, the game announces nothing at login. Across 59 logins the burst came
# within 58 s of the first thing the log said in game, so this long with none: all gone.
NO_BURST_S = 120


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
        *,
        contracts: bool = True,
        on_place: Callable[[str], None] = lambda system: None,
    ) -> None:
        self.contracts = contracts  # False: only the star system is wanted (UEX Lookup)
        self.on_place = on_place
        self.system = ""  # the star system of the last place the log named
        self.store = store
        self.game = game
        self.on_change = on_change
        self.parser = Parser()
        self.tracker = ContractTracker()
        self.warnings: list[str] = []
        self._start_session()
        self.tailer = Tailer(
            Path(channel) / LOG_NAME, self._lines, on_new_session=self._new_session
        )

    def poll(self) -> int:
        n = self.tailer.poll()
        if n == 0:  # caught up with the log
            self._settle(caught_up=True)
        return n

    def _new_session(self) -> None:
        self.parser.reset()
        self.tracker = ContractTracker()
        self._start_session()

    def _start_session(self) -> None:
        # Held from before: contracts the log gave us (not hand-made ones).
        self.held = {cid for cid in self.store.active if not cid.startswith("hand-")}
        self.mentioned: set[str] = set()
        self.login_at: datetime | None = None  # the burst, in log time
        self.login_seen = 0.0  # ... and when we read it
        self.latest: datetime | None = None
        self.in_game: datetime | None = None  # the first event this session, in log time
        self.in_game_seen = 0.0
        self.settled = False

    def _settle(self, caught_up: bool = False) -> None:
        """Past the login burst: move held contracts it didn't name to the history."""
        if self.settled or not self.contracts:
            return
        if self.login_at is not None:
            since, seen, wait = self.login_at, self.login_seen, SETTLE_S
        elif self.in_game is not None:  # in game, no burst: the game holds none of them
            since, seen, wait = self.in_game, self.in_game_seen, NO_BURST_S
        else:
            return
        by_log = self.latest is not None and self.latest - since >= timedelta(seconds=wait)
        by_clock = caught_up and time.monotonic() - seen >= wait
        if not (by_log or by_clock):
            return
        self.settled = True
        gone = [
            self.store.active[cid]
            for cid in sorted(self.held - self.mentioned)
            if cid in self.store.active
        ]
        if not gone:
            return
        when = datetime.now(UTC).isoformat()
        for c in gone:
            self.store.end(c, "gone", when)
        log.info("Game.log: %d contract(s) from before weren't announced at login.", len(gone))
        self._save()
        self.on_change()

    def _lines(self, lines: list[str]) -> None:
        changed = False
        for event in self.parser.feed_all(lines):
            if event.mission_id:
                self.mentioned.add(event.mission_id)
            if event.time is not None:
                self.latest = event.time
                if self.in_game is None:
                    self.in_game, self.in_game_seen = event.time, time.monotonic()
            if event.kind == "contract_accepted" and self.login_at is None and event.time:
                self.login_at, self.login_seen = event.time, time.monotonic()
            if event.kind == "location":
                system = system_of(event.fields.get("location", ""))
                if system and system != self.system:
                    self.system = system
                    self.on_place(system)
                continue
            if not self.contracts:
                continue
            logged = self.tracker.feed(event)
            if logged is not None and logged.mission_id:
                from_log(self.store, logged, self.game)
                changed = True
        for name in self.parser.missing():
            if name not in self.warnings:
                self.warnings.append(name)
                log.warning("Game.log: no %s line yet; the game may have changed it.", name)
        if changed:
            self._save()
            self.on_change()
        self._settle()

    def _save(self) -> None:
        try:
            self.store.save()
        except OSError as exc:
            log.warning("Couldn't save contracts: %s", exc)


def describe(config: dict, watch: LogWatch | None) -> tuple[str, bool]:
    """What the game log reader is doing, for Settings: (text, is it a warning)."""
    if not (config.get("contracts") or {}).get("enabled", True):
        return "Off. The Contract Board stays as it is.", False
    if not config.get("active_channel"):
        return "Choose your game folder in Settings › General first.", True
    if watch is None:
        return "Starts once Void Command has read your keybinds.", False
    if not watch.tailer.path.is_file():
        return "Waiting for Star Citizen to start.", False
    if watch.warnings:
        n = len(watch.warnings)
        return (
            f"Reading the game log, but {n} kind{'s' if n != 1 else ''} of line it expected "
            "hasn't appeared. A game update may have changed them, so some contracts might "
            "not show.",
            True,
        )
    n = len(watch.store.board())
    return f"Reading the game log. {n} contract{'s' if n != 1 else ''} on the board.", False
