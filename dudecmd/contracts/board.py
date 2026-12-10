"""From the game log to the board, and the board's views (spec 7.2, 7.5).

`from_log` folds what the log reader knows into the store. The views answer "what do I
do where?" (By Stop), "what's in each contract?" (By Contract) and "how much of each
cargo, from where to where?" (By Cargo). They're plain data, so the overlay only draws.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from dudecmd.contracts.gamedata import GameData, find, read_objective
from dudecmd.contracts.model import Contract, ContractStore

OUTCOMES = (("abandon", "abandoned"), ("fail", "failed"))
DEFAULT_BOXES = (8, 4, 2, 1)  # SCU box sizes, largest first (Jakob's Pyro breakdown)


def _status(outcome: str) -> str:
    low = outcome.lower()
    return next((s for word, s in OUTCOMES if word in low), "complete")


def from_log(store: ContractStore, logged, game: GameData) -> Contract | None:
    """Add or update a contract from the log reader's Contract. Returns the store's one."""
    cid = logged.mission_id
    c = store.get(cid)
    if c is None:
        c = Contract(cid, accepted_at=logged.accepted.isoformat() if logged.accepted else "")
        store.active[cid] = c
    c.title = c.title or logged.title
    c.shared = c.shared or logged.shared
    c.tags = c.tags or list(logged.tags)
    for text in logged.objectives:
        _objective(c, text, game)
    if logged.outcome is not None and c.status == "active":
        when = logged.ended.isoformat() if logged.ended else ""
        store.end(c, _status(logged.outcome), when)
    return c


def _objective(c: Contract, text: str, game: GameData) -> None:
    o = read_objective(text, game.patterns)
    if o is None:
        return
    item = find(o.item, game.cargo) if o.item else None
    place = find(o.place, game.places) if o.place else None
    cargo = item.name if item else ""
    where = "dropoff" if o.kind == "deliver" else "pickup"
    leg = None
    if cargo and place:
        leg = c.leg(cargo=cargo, **{where: place.name})
    if leg is None and cargo:  # the same cargo, the other end already known
        leg = next((lg for lg in c.legs if lg.cargo == cargo and not getattr(lg, where)), None)
    if leg is None:
        leg = c.add_leg()
    if item:
        leg.put("cargo", item.name, item.sure)
    if place:
        leg.put(where, place.name, place.sure)
    if o.total is not None:
        leg.put("scu", o.total)
    if o.amount is not None:
        leg.scu_done = o.amount
        if o.total and o.amount >= o.total:
            leg.done = True


# -- views --
@dataclass
class Step:
    what: str  # pickup | dropoff
    cargo: str
    scu: int | None
    contract: str  # its title
    leg_id: str
    done: bool = False
    unsure: list[str] = field(default_factory=list)  # fields that aren't sure


@dataclass
class Stop:
    place: str  # "" when nobody knows yet
    steps: list[Step]

    @property
    def done(self) -> bool:
        return all(s.done for s in self.steps)


def by_stop(contracts: list[Contract], order: list[str] | None = None) -> list[Stop]:
    """Each place with what to pick up and drop off there. The player's own order first
    (places they dragged); then pickups before the drops they feed. Finished stops last."""
    stops: dict[str, Stop] = {}
    rank_of: dict[str, int] = {}
    for c in contracts:
        for lg in sorted(c.legs, key=lambda lg: lg.order):
            unsure = [f for f in ("cargo", "scu") if lg.sureness(f) != "sure"]
            for what, place in (("pickup", lg.pickup), ("dropoff", lg.dropoff)):
                if what == "pickup" and not place:
                    continue  # pickups aren't in the log; most legs never have one
                stop = stops.setdefault(place, Stop(place, []))
                rank = lg.order + (0 if what == "pickup" else 1000)
                rank_of[place] = min(rank_of.get(place, rank), rank)
                extra = [] if lg.sureness(what) == "sure" else [what]
                stop.steps.append(
                    Step(what, lg.cargo, lg.scu, c.title, lg.id, lg.done, unsure + extra)
                )
    mine = {p: i for i, p in enumerate(order or [])}
    return sorted(
        stops.values(),
        key=lambda s: (s.done, mine.get(s.place, len(mine)), rank_of[s.place]),
    )


@dataclass
class CargoLine:
    cargo: str
    scu: int
    froms: list[str]
    tos: list[str]


def by_cargo(contracts: list[Contract]) -> list[CargoLine]:
    lines: dict[str, CargoLine] = {}
    for c in contracts:
        for lg in c.legs:
            if lg.done:
                continue
            line = lines.setdefault(lg.cargo, CargoLine(lg.cargo, 0, [], []))
            line.scu += lg.scu or 0
            for place, into in ((lg.pickup, line.froms), (lg.dropoff, line.tos)):
                if place and place not in into:
                    into.append(place)
    return sorted(lines.values(), key=lambda line: -line.scu)


def one_place(contract: Contract) -> str:
    """ "4 pickups → Waukesha" for a contract that all goes to one place, else ""."""
    tos = {lg.dropoff for lg in contract.legs}
    if len(contract.legs) < 2 or len(tos) != 1 or "" in tos:
        return ""
    return f"{len(contract.legs)} pickups → {tos.pop()}"


def boxes(scu: int, sizes=DEFAULT_BOXES) -> list[tuple[int, int]]:
    """SCU split into the largest boxes first: 20 -> [(8, 2), (4, 1)]."""
    out = []
    for size in sorted({s for s in sizes if s > 0}, reverse=True):
        n, scu = divmod(scu, size)
        if n:
            out.append((size, n))
    return out


def boxes_label(scu: int | None, sizes=DEFAULT_BOXES) -> str:
    if not scu:
        return ""
    return " + ".join(f"{n} × {size}" for size, n in boxes(scu, sizes))


def move_stop(order: list[str], stops: list[Stop], place: str, to: int) -> list[str]:
    """The new stop order after the player moves one stop to position `to`."""
    places = [s.place for s in stops]
    if place not in places:
        return order
    places.remove(place)
    places.insert(max(0, min(to, len(places))), place)
    return places


def summary(contracts: list[Contract], order: list[str] | None = None) -> str:
    """For the strip and "next stop": the next thing to do, or a count."""
    stops = [s for s in by_stop(contracts, order) if not s.done and s.place]
    if not stops:
        n = len(contracts)
        return f"{n} contract{'s' if n != 1 else ''}" if n else ""
    s = stops[0]
    todo = [x for x in s.steps if not x.done]
    picks = [x for x in todo if x.what == "pickup"]
    drops = [x for x in todo if x.what == "dropoff"]
    parts = []
    if picks:
        parts.append("pick up " + " · ".join(_amount(x) for x in picks))
    if drops:
        parts.append("drop off " + " · ".join(_amount(x) for x in drops))
    return f"Next: {s.place}: {', '.join(parts)}"


def _amount(step: Step) -> str:
    scu = f"{step.scu} SCU " if step.scu else ""
    return f"{scu}{step.cargo or 'cargo'}"
