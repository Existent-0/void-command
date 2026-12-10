"""Contract events folded into contracts.

- The game logs Contract Accepted again for every contract still held at login, so a
  contract is keyed by its mission id and keeps the earliest accept.
- A share shows up as Contract Shared (all-zero id), then Contract Accepted with the real
  id a few seconds later: that accept is marked shared.
- A contract ends on EndMission / MissionEnded (by id) or Contract Complete (by title,
  when the line has no id and only one open contract has that title).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from dudecmd.gamelog.parser import Event

SHARE_WINDOW = timedelta(seconds=30)


@dataclass
class Contract:
    mission_id: str
    title: str
    accepted: datetime | None
    shared: bool = False
    objectives: list[str] = field(default_factory=list)
    ended: datetime | None = None
    outcome: str | None = None  # Complete, Abandon, Fail... as the game says it

    @property
    def open(self) -> bool:
        return self.outcome is None


class ContractTracker:
    def __init__(self) -> None:
        self.contracts: dict[str, Contract] = {}
        self._shares: list[tuple[str, datetime | None]] = []  # (title, when)
        self._last_accepted: str | None = None

    def open_contracts(self) -> list[Contract]:
        return [c for c in self.contracts.values() if c.open]

    def feed(self, event: Event) -> Contract | None:
        """The contract this event changed, if any."""
        handler = getattr(self, f"_on_{event.kind}", None)
        return handler(event) if handler else None

    def feed_all(self, events) -> None:
        for e in events:
            self.feed(e)

    # -- events --
    def _on_contract_accepted(self, e: Event) -> Contract | None:
        mid = e.mission_id
        if mid is None:
            return None
        title = e.fields.get("title", "")
        known = self.contracts.get(mid)
        if known is not None:  # the login re-announce: keep the earliest
            if known.accepted and e.time and e.time < known.accepted:
                known.accepted = e.time
            self._last_accepted = mid
            return known
        contract = Contract(mid, title, e.time, shared=self._take_share(title, e.time))
        self.contracts[mid] = contract
        self._last_accepted = mid
        return contract

    def _on_contract_shared(self, e: Event) -> None:
        self._shares.append((e.fields.get("title", ""), e.time))

    def _on_share_push(self, e: Event) -> Contract | None:
        mid = e.mission_id
        if mid and mid in self.contracts:
            self.contracts[mid].shared = True
            return self.contracts[mid]
        return None

    def _on_new_objective(self, e: Event) -> Contract | None:
        contract = self.contracts.get(e.mission_id or self._last_accepted or "")
        text = e.fields.get("text")
        if contract is None or not text:
            return None
        if text not in contract.objectives:
            contract.objectives.append(text)
        return contract

    def _on_contract_complete(self, e: Event) -> Contract | None:
        contract = self.contracts.get(e.mission_id or "")
        if contract is None:
            title = e.fields.get("title", "")
            matches = [c for c in self.open_contracts() if c.title == title]
            if len(matches) != 1:
                return None
            contract = matches[0]
        return self._end(contract, e.time, "Complete")

    def _on_end_mission(self, e: Event) -> Contract | None:
        contract = self.contracts.get(e.mission_id or "")
        if contract is None:
            return None
        return self._end(contract, e.time, e.fields.get("completion") or "Ended", replace=True)

    def _on_mission_ended(self, e: Event) -> Contract | None:
        contract = self.contracts.get(e.mission_id or "")
        if contract is None:
            return None
        return self._end(contract, e.time, "Ended")

    # -- helpers --
    def _end(self, c: Contract, when, outcome: str, replace: bool = False) -> Contract:
        """EndMission's CompletionType is the most exact outcome, so it may overwrite."""
        if c.outcome is None or (replace and c.outcome in ("Complete", "Ended")):
            c.outcome = outcome
            c.ended = c.ended or when
        return c

    def _take_share(self, title: str, when: datetime | None) -> bool:
        for i, (t, at) in enumerate(self._shares):
            close = at is None or when is None or timedelta(0) <= when - at <= SHARE_WINDOW
            if t == title and close:
                del self._shares[i]
                return True
        return False
