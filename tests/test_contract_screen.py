"""Reading mobiGlas contract pages for the Contract Board's exact cargo and SCU."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from test_contracts import INI, _accepted, game
from test_ui import qapp, service  # noqa: F401
from test_voice import index  # noqa: F401

from dudecmd.contracts import screen
from dudecmd.contracts.board import from_screen, same_title, screen_match
from dudecmd.contracts.model import Contract, ContractStore


@dataclass
class Line:
    text: str
    box: tuple[int, int, int, int]
    score: float = 1.0


def _rows(texts, x=10, top=0, height=28, gap=34):
    return [Line(t, (x, top + i * gap, 600, height)) for i, t in enumerate(texts)]


# What the reader found under the heading on a real page (3440 x 1440), wrapped lines,
# bullets read as letters, the "O" it reads for 0, and the button under the list.
PAGE = _rows(
    [
        "Deliver O/23 SCU of Aluminum to Everus Harbor above",
        "Hurston.",
        "Collect Aluminum from CRU-L1 Ambitious Dream",
        "Station.",
        "Deliver 0/22 SCU of Titanium to Seraphim Station above",
        "Crusader. D Collect Titanium from CRU-L1 Ambitious Dream",
        "Station. ACCEPT OFFER",
    ]
)


def test_a_page_reads_as_whole_objectives():
    assert screen.objectives(PAGE) == [
        "Deliver 0/23 SCU of Aluminum to Everus Harbor above Hurston",
        "Collect Aluminum from CRU-L1 Ambitious Dream Station",
        "Deliver 0/22 SCU of Titanium to Seraphim Station above Crusader",
        "Collect Titanium from CRU-L1 Ambitious Dream Station",
    ]
    assert screen.objectives(_rows(["to Jackson's Swap on Pyro lI"])) == []  # no start
    two = screen.objectives(_rows(["Deliver 0/32 SCU of Hydrogen to Jackson's Swap on Pyro lI"]))
    assert two == ["Deliver 0/32 SCU of Hydrogen to Jackson's Swap on Pyro II"]


def test_the_title_and_heading():
    t = screen.title(_rows(["Member | Medium Haul | from CRU-L1 Ambitious", "Dream Station [BP]*"]))
    assert t == "Member | Medium Haul | from CRU-L1 Ambitious Dream Station"
    assert screen.is_heading("PRIMARY OBJECTIVES") and not screen.is_heading("DETAILS")
    assert screen.heading_like((0, 0, 363, 37), 1440) and not screen.heading_like(
        (0, 0, 900, 37), 1440
    )
    assert screen.region((100, 200, 100, 10), screen.OBJECTIVES) == (90, 210, 250, 160)


def test_same_titles_allow_for_the_readers_slips():
    log = "Rookie | Interstellar Large Haul | from ArcCorp Mining Area157"
    assert same_title("Rookie I Interstellar Large Haul I from ArcCorp Mining Area157", log)
    assert not same_title("Member | Medium Haul | from MIC-L2 Long Forest Station", log)


def _gd():
    g = game()
    g.cargo |= {"Aluminum", "Titanium"}
    g.places.update(
        {"Everus Harbor above Hurston": "stanton", "Seraphim Station above Crusader": "stanton"}
    )
    return g


def test_a_page_fills_in_the_contracts_stops():
    """Each delivery and the collect under it are one stop, with the exact SCU. Read
    again, nothing changes; a place the game's list doesn't have is kept as read."""
    c = Contract("x", title="Member | Medium Haul | from CRU-L1 Ambitious Dream Station")
    leg = c.add_leg()
    leg.put("pickup", "CRU-L1 Ambitious Dream Station", "sure", "title")
    objs = screen.objectives(PAGE)
    assert from_screen(c, objs, _gd()) is True
    got = sorted((lg.cargo, lg.scu, lg.pickup, lg.dropoff) for lg in c.legs)
    assert got == [
        ("Aluminum", 23, "CRU-L1 Ambitious Dream Station", "Everus Harbor above Hurston"),
        ("Titanium", 22, "CRU-L1 Ambitious Dream Station", "Seraphim Station above Crusader"),
    ]
    assert from_screen(c, objs, _gd()) is False


def test_same_titled_contracts_take_pages_in_turn():
    store = ContractStore(None)
    a = Contract("a", title="Junior | Small Haul | X > Y", accepted_at="1")
    b = Contract("b", title="Junior | Small Haul | X > Y", accepted_at="2")
    store.active.update(a=a, b=b)
    for c in (a, b):
        c.add_leg().put("dropoff", "Y", "sure", "title")
    assert screen_match(store, "Junior | Small Haul | X > Y") is a
    a.legs[0].put("scu", 9)
    assert screen_match(store, "Junior | Small Haul | X > Y") is b
    b.legs[0].put("scu", 5)
    assert screen_match(store, "Junior | Small Haul | X > Y") is None  # can't tell which


def test_a_page_read_before_accepting_lands_on_the_contract(tmp_path):
    """Read while deciding, the page waits; the log's accept a moment later picks it up."""
    from dudecmd.contracts.gamedata import GameData
    from dudecmd.contracts.live import LogWatch
    from dudecmd.importer.localization import parse_global_ini

    g = GameData.from_ini(parse_global_ini(INI))
    g.cargo |= {"Aluminum", "Titanium"}
    store = ContractStore(tmp_path / "contracts.json")
    channel = tmp_path / "LIVE"
    channel.mkdir()
    log = channel / "Game.log"
    log.write_text("<2026-12-12T07:00:00.000Z> Log started\n", encoding="utf-8")
    w = LogWatch(channel, store, g)
    w.poll()
    title = "Member | Medium Haul | from CRU-L1 Ambitious Dream Station"
    w.screen_read(title, screen.objectives(PAGE))
    assert not store.active  # not accepted yet
    with open(log, "a", encoding="utf-8") as f:
        f.write(
            _accepted("2026-12-12T07:01:00.000Z", "11111111-aaaa-4bbb-8ccc-000000000001", title)
        )
    w.poll()
    c = store.active["11111111-aaaa-4bbb-8ccc-000000000001"]
    assert sorted(lg.scu for lg in c.legs) == [22, 23]
    assert not w.offers  # one page, one contract


class FakeEngine:
    """Finds a heading-shaped box and the page's lines; reads them as given."""

    def __init__(self, heading=True):
        self.heading = heading
        self.reads = 0

    def find(self, image, max_side=1920):
        return [(200, 100, 363, 37), (40, 40, 120, 30)] if self.heading else [(40, 40, 120, 30)]

    def read_lines(self, crops, allowed=None):
        return [
            Line("PRIMARY OBJECTIVES" if c.shape[1] == 363 else "Reward", (0, 0, 1, 1))
            for c in crops
        ]

    def read(self, image, max_side=1920, allowed=None, min_score=0.5):
        self.reads += 1
        if image.shape[0] > 300:  # the objectives column
            return PAGE
        return _rows(["Member | Medium Haul | from CRU-L1 Ambitious Dream Station [BP]*"])


def _window(monkeypatch, image):
    from dudecmd import system

    def grab(hide=(), area=None):
        H, W = image.shape[:2]  # noqa: N806
        if area is None:
            return image, (0, 0), (W, H)
        fx, fy, fw, fh = area
        crop = image[round(fy * H) : round((fy + fh) * H), round(fx * W) : round((fx + fw) * W)]
        return crop, (0, 0), (W, H)

    monkeypatch.setattr(system, "grab_game_window", grab)


def test_the_reader_reads_a_page_once_until_it_changes(monkeypatch):
    from dudecmd.ocr.contract_reader import ContractReader

    image = np.zeros((1440, 3440, 3), np.uint8)
    _window(monkeypatch, image)
    got = []
    r = ContractReader(lambda t, o: got.append((t, o)), FakeEngine())
    assert r.read_once() is True
    title, objs = got[0]
    assert title.startswith("Member | Medium Haul") and objs[0].startswith("Deliver 0/23 SCU")
    assert r.read_once() is False and len(got) == 1  # the same page: not read again
    image[600:700, 1000:1500] = 200  # it scrolled
    assert r.read_once() is True and len(got) == 2


def test_the_reader_reads_nothing_without_a_contract_page(monkeypatch):
    from dudecmd.ocr.contract_reader import ContractReader

    _window(monkeypatch, np.zeros((1440, 3440, 3), np.uint8))
    eng = FakeEngine(heading=False)
    r = ContractReader(lambda t, o: None, eng)
    assert r.read_once() is False and eng.reads == 0


def test_the_reader_runs_only_with_the_board_and_its_setting(service):  # noqa: F811
    service.config.setdefault("contracts", {})["read_screen"] = False
    assert not service.contract_reading_on()
