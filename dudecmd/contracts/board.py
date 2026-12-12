"""From the game log to the board, and the board's views (spec 7.2, 7.5).

`from_log` folds what the log reader knows into the store. The views answer "what do I
do where?" (By Stop), "what's in each contract?" (By Contract) and "how much of each
cargo, from where to where?" (By Cargo). They're plain data, so the overlay only draws.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from dudecmd.contracts.gamedata import GameData, find, read_objective
from dudecmd.contracts.model import Contract, ContractStore

OUTCOMES = (("abandon", "abandoned"), ("fail", "failed"))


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
    _title_route(c, game)
    _drop_title_echoes(c)
    nyx_gateway(c, game)
    if logged.outcome is not None and c.status == "active":
        when = logged.ended.isoformat() if logged.ended else ""
        store.end(c, _status(logged.outcome), when)
    return c


NYX_GATEWAY = "Nyx Gateway"
# What a place reads as when the game didn't fill it in.
_PLACEHOLDER = re.compile(
    r"~mission\(|[\[\]<>{}%]|^\W*$|^(location|locationname|destination|unknown)$", re.I
)


def _title_only(leg) -> bool:
    """A stop that only has what the title said: no cargo, nothing from the log."""
    return (
        not leg.cargo
        and leg.scu is None
        and all(src == "title" for src in (leg.source or {}).values())
    )


def _drop_title_echoes(c: Contract) -> None:
    """A title-only stop whose places a real stop already covers is the same stop seen
    twice (it showed as an extra line with "?" cargo): drop it."""
    real = [lg for lg in c.legs if not _title_only(lg)]
    for lg in [x for x in c.legs if _title_only(x)]:
        covered = any(
            all(
                not getattr(lg, k) or getattr(lg, k) == getattr(r, k) for k in ("pickup", "dropoff")
            )
            for r in real
        )
        if covered:
            c.legs.remove(lg)


def route_from_title(title: str) -> tuple[str | None, str | None]:
    """The places in a hauling title's last part: "Gaslight > Ruin Station", "to Ruin
    Station", "from Port Tressler". None: the title doesn't say; "": it's left blank."""
    route = title.split("|")[-1].strip() if "|" in title else ""
    if ">" in route:
        a, b = route.split(">", 1)
        return a.strip(), b.strip()
    low = route.lower()
    if low.startswith("to ") or low == "to":
        return None, route[3:].strip()
    if low.startswith("from ") or low == "from":
        return route[5:].strip(), None
    return None, None


def _title_route(c: Contract, game: GameData) -> None:
    """Fill places the objectives didn't give from the title. Untracked and shared
    contracts log no objectives, but their titles often name the route."""
    frm, to = route_from_title(c.title)
    if frm is None and to is None:
        return
    if not c.legs:
        c.add_leg()
    many = len(c.legs) > 1  # the title doesn't say which leg: only a guess then
    for name, read in (("pickup", frm), ("dropoff", to)):
        if not read or _PLACEHOLDER.search(read):
            continue
        found = find(read, game.places)
        if found.sure == "unknown":
            continue
        sure = "guess" if many and found.sure == "sure" else found.sure
        for leg in c.legs:
            if not getattr(leg, name):
                leg.put(name, found.name, sure, "title")


def nyx_gateway(c: Contract, game: GameData) -> None:
    """A game bug on Red Wind hauling in Pyro: a destination that shows the same station
    as the pickup, or a placeholder, is really Nyx Gateway. Marked as a guess, so the
    board shows ~Nyx Gateway; anything the player set stays."""
    places = [p for lg in c.legs for p in (lg.pickup, lg.dropoff) if p]
    frm, to = route_from_title(c.title)
    places += [p for p in (frm, to) if p]
    in_pyro = any(game.places.get(p) == "pyro" for p in places)
    if not (in_pyro or game.is_red_wind(c.title)):
        return
    title_blank = to is not None and (not to or bool(_PLACEHOLDER.search(to)))
    title_twice = bool(frm and to and frm.lower() == to.lower())
    for leg in c.legs:
        if leg.source.get("dropoff") == "hand" or leg.dropoff == NYX_GATEWAY:
            continue
        twice = bool(leg.dropoff) and leg.dropoff == leg.pickup
        unreadable = bool(leg.dropoff) and (
            leg.sure.get("dropoff") == "unknown" or bool(_PLACEHOLDER.search(leg.dropoff))
        )
        missing = not leg.dropoff and title_blank
        if twice or unreadable or missing or (title_twice and leg.dropoff == to):
            leg.dropoff = NYX_GATEWAY
            leg.sure["dropoff"] = "guess"
            leg.source["dropoff"] = "fix"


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
    if leg is None:  # a stop made from the title alone, before the objective came
        here = place.name if place else ""
        leg = next(
            (lg for lg in c.legs if _title_only(lg) and getattr(lg, where) in ("", here)),
            None,
        )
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
