"""What a mining scan's signature value means.

A scan shows one rock's signature times the number of rocks. Each ship ore has its own
value for one rock, and its rarity caps how many rocks a cluster can have.

Gems are different: every gem the ROC can mine shows 4,000 a deposit, and every gem you
mine by hand shows 3,000, so the value alone can't say which gem it is. Those list every
gem they could be. Salvage shows 2,000 a piece.

The values are from Star Citizen 4.10.3. They rarely change; tools/check_signatures.py
looks for each one in the game's data after a patch.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

GAME_VERSION = "4.10.3"

RARITY_MAX = {"Legendary": 2, "Epic": 3, "Rare": 4, "Uncommon": 5, "Common": 6}

# (name, one rock's signature, rarity), ship mining.
ORES: list[tuple[str, int, str]] = [
    ("Quantainium", 3170, "Legendary"),
    ("Stileron", 3185, "Legendary"),
    ("Savrilium", 3200, "Legendary"),
    ("Ouratite", 3370, "Epic"),
    ("Riccite", 3385, "Epic"),
    ("Lindinium", 3400, "Epic"),
    ("Beryl", 3540, "Rare"),
    ("Taranite", 3555, "Rare"),
    ("Borase", 3570, "Rare"),
    ("Gold", 3585, "Rare"),
    ("Bexalite", 3600, "Rare"),
    ("Laranite", 3825, "Uncommon"),
    ("Aslarite", 3840, "Uncommon"),
    ("Titanium", 3855, "Uncommon"),
    ("Tungsten", 3870, "Uncommon"),
    ("Agricium", 3885, "Uncommon"),
    ("Torite", 3900, "Uncommon"),
    ("Hephaestanite", 4180, "Common"),
    ("Tin", 4195, "Common"),
    ("Quartz", 4210, "Common"),
    ("Corundum", 4225, "Common"),
    ("Copper", 4240, "Common"),
    ("Silicon", 4255, "Common"),
    ("Iron", 4270, "Common"),
    ("Aluminum", 4285, "Common"),
    ("Ice", 4300, "Common"),
]

# Gems a vehicle (the ROC) can mine, and gems mined by hand. Carinite, Jaclium, Sadaryx,
# and Saldynium come both ways.
VEHICLE_GEMS = ("Beradom", "Carinite", "Feynmaline", "Glacosite", "Jaclium", "Sadaryx", "Saldynium")
HAND_GEMS = (
    "Aphorite",
    "Carinite",
    "Dolivine",
    "Hadanite",
    "Jaclium",
    "Janalite",
    "Sadaryx",
    "Saldynium",
)

# (name, one deposit's signature, the most a scan shows, what it can be).
DEPOSITS: list[tuple[str, int, int, tuple[str, ...]]] = [
    ("ROC Minable", 4000, 7, VEHICLE_GEMS),
    ("Hand Minable", 3000, 10, HAND_GEMS),
    ("Salvage", 2000, 15, ()),
]


@dataclass(frozen=True)
class Match:
    name: str
    count: int
    rarity: str = ""  # ship ores only
    could_be: tuple[str, ...] = ()  # every gem it could be

    @property
    def text(self) -> str:
        return f"{self.name} × {self.count}"

    @property
    def detail(self) -> str:
        return " · ".join(self.could_be)


def _table() -> dict[int, list[Match]]:
    table: dict[int, list[Match]] = {}
    for name, value, rarity in ORES:
        for n in range(1, RARITY_MAX[rarity] + 1):
            table.setdefault(value * n, []).append(Match(name, n, rarity))
    for name, value, most, could_be in DEPOSITS:
        for n in range(1, most + 1):
            table.setdefault(value * n, []).append(Match(name, n, could_be=could_be))
    return table


TABLE = _table()


def identify(value: int) -> list[Match]:
    """Everything a scan value can be, ship ores first. Empty when it can't be a scan:
    a misread number almost never lands on a real value."""
    return list(TABLE.get(value, ()))


_NUMBER = re.compile(r"(?<![\d.,])(\d{1,2}[,.\s]?\d{3})(?![\d]|[.,]\d)")


def numbers_in(text: str) -> list[int]:
    """Whole numbers from 1,000 to 99,999 in a line of text: "6,340", "6340", or "6 340"."""
    out = []
    for m in _NUMBER.finditer(text):
        digits = re.sub(r"\D", "", m.group(1))
        if digits:
            out.append(int(digits))
    return out


@dataclass(frozen=True)
class Scan:
    value: int
    matches: tuple[Match, ...]

    @property
    def value_text(self) -> str:
        return f"{self.value:,}"


def scans_in(lines: list[str]) -> list[Scan]:
    """Every scan value in some lines of text, once each, in the order they came."""
    seen: dict[int, Scan] = {}
    for line in lines:
        for v in numbers_in(line):
            if v not in seen:
                found = identify(v)
                if found:
                    seen[v] = Scan(v, tuple(found))
    return list(seen.values())
