"""Keys and combos Void Command never suggests, each with a short reason (spec A3).

From data (reserved.json), plus rules worked out at run time:
* F1 to F12: never bare. With modifiers only when no default bind in the game uses that
  F key in any form, and then ranked last (suggest.py). Built from the game's own
  defaults at each import, so it stays right after a patch.
* Right Alt on keyboard layouts with AltGr (German, French, Polish...), where it sends
  Ctrl + Alt.
* Void Command's own push-to-talk, Abort, and Mute keys.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from dudecmd.binds.combo import Combo

RESERVED_FILE = Path(__file__).with_name("reserved.json")
F_KEY = re.compile(r"^f([1-9]|1[0-2])$")

# Draft wording, waiting on copy approval (spec 0A).
WHY_F_KEY = "The game uses this F key"
WHY_BARE_F_KEY = "F keys are only suggested with a modifier"
WHY_ALTGR = "On your keyboard layout Right Alt types extra characters"
WHY_OWN = "Void Command uses it"


def is_f_key(token: str) -> bool:
    return bool(F_KEY.match(token))


@dataclass
class Reserved:
    keys: dict[str, str] = field(default_factory=dict)  # key -> reason, in any combo
    combos: dict[Combo, str] = field(default_factory=dict)  # exact combos
    f_keys_in_game: set[str] = field(default_factory=set)
    altgr: bool = False

    @classmethod
    def load(
        cls,
        *,
        default_keys: Iterable[str] = (),
        own_hotkeys: Iterable[str] = (),
        altgr: bool = False,
        path: Path = RESERVED_FILE,
    ) -> Reserved:
        """default_keys: every key any default bind in the game uses, in any form.
        own_hotkeys: Void Command's trigger texts ("capslock", "lalt+v", "mouse4"...)."""
        data = json.loads(path.read_text(encoding="utf-8"))
        r = cls(altgr=altgr)
        for entry in data.get("keys", []):
            for k in entry["keys"]:
                r.keys[k] = entry["reason"]
        for entry in data.get("combos", []):
            r.combos[Combo.parse(entry["combo"])] = entry["reason"]
        r.f_keys_in_game = {k for k in default_keys if is_f_key(k)}
        for text in own_hotkeys:
            if not text or text.startswith("joy:") or text.startswith("mouse"):
                continue
            try:
                combo = Combo.parse(text)
            except (IndexError, ValueError):
                continue
            if combo.modifiers:
                r.combos[combo] = WHY_OWN
            else:
                r.keys[combo.key] = WHY_OWN
        return r

    def why(self, combo: Combo) -> str | None:
        """The reason a combo is never suggested, or None if it may be."""
        if combo.key in self.keys:
            return self.keys[combo.key]
        if combo in self.combos:
            return self.combos[combo]
        if is_f_key(combo.key):
            if not combo.modifiers:
                return WHY_BARE_F_KEY
            if combo.key in self.f_keys_in_game:
                return WHY_F_KEY
        if self.altgr and "ralt" in combo.modifiers:
            return WHY_ALTGR
        return None

    def allows(self, combo: Combo) -> bool:
        return self.why(combo) is None
