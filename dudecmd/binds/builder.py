"""Keybind Builder (spec Epic B): the answers, and the keybinds they make. No Qt here.

The pages only gather answers (kept in config["builder"], so a closed builder reopens where
it left off). `plan()` turns them into the list the review page shows, and only the review
page's Apply writes anything, through the bind session.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field

from dudecmd.binds.combo import MOD_ORDER, Combo
from dudecmd.binds.session import BindSession
from dudecmd.binds.situations import Choice, Situation, Situations
from dudecmd.binds.suggest import CANDIDATE_KEYS, HANDS, VOICE, all_layers
from dudecmd.binds.writer import Change
from dudecmd.importer.display import key_name
from dudecmd.importer.model import KEYBOARD, MOUSE, Action, Bind

# What are you building?
FRESH = "fresh"  # start from the game's defaults
IMPROVE = "improve"  # keep what you have, fill the gaps
VOICE_SET = "voice"  # a set only voice and the Macro Pad press
GROUP = "group"  # a whole group (emotes) on one layer
IMPORT = "import"  # take situations from a layout file

KBM = "kbm"

# Each essential
KEEP = "keep"
DEFAULT = "default"
SUGGESTED = "suggested"
OWN = "own"

# Toggle or separate on and off
TOGGLE = "toggle"
SEPARATE = "separate"
BOTH = "both"

# Everything else in a situation
SUGGEST_REST = "suggest"
LEAVE = "leave"


@dataclass
class Answers:
    goal: str | None = None
    setup: str | None = None
    situations: list[str] = field(default_factory=list)
    picks: dict[str, dict] = field(default_factory=dict)  # action id -> {"how", "combo"}
    choices: dict[str, str] = field(default_factory=dict)  # choice toggle id -> answer
    rest: dict[str, str] = field(default_factory=dict)  # situation id -> answer
    page: str = ""
    group: str | None = None  # GROUP: a group id
    layer: str | None = None  # GROUP: its modifiers, "rctrl+ralt"
    layout: str | None = None  # IMPORT: the file
    take: list[str] = field(default_factory=list)  # IMPORT: situation ids to take
    devices: dict[str, int] = field(default_factory=dict)  # IMPORT: file js -> mine, 0 skips

    @classmethod
    def from_config(cls, config: dict) -> Answers:
        d = config.get("builder") or {}
        return cls(
            d.get("goal"),
            d.get("setup"),
            [s for s in d.get("situations", []) if isinstance(s, str)],
            {k: v for k, v in (d.get("picks") or {}).items() if isinstance(v, dict)},
            dict(d.get("choices") or {}),
            dict(d.get("rest") or {}),
            d.get("page", ""),
            d.get("group"),
            d.get("layer"),
            d.get("layout"),
            [t for t in d.get("take", []) if isinstance(t, str)],
            {str(k): int(v) for k, v in (d.get("devices") or {}).items()},
        )

    def to_config(self, config: dict) -> None:
        config["builder"] = {
            "goal": self.goal,
            "setup": self.setup,
            "situations": list(self.situations),
            "picks": dict(self.picks),
            "choices": dict(self.choices),
            "rest": dict(self.rest),
            "page": self.page,
            "group": self.group,
            "layer": self.layer,
            "layout": self.layout,
            "take": list(self.take),
            "devices": dict(self.devices),
        }

    def empty(self) -> bool:
        return self.goal is None

    def pick(self, aid: str) -> tuple[str | None, Combo | None]:
        p = self.picks.get(aid) or {}
        combo = p.get("combo")
        return p.get("how"), (Combo.parse(combo) if combo else None)

    def set_pick(self, aid: str, how: str, combo: Combo | None = None) -> None:
        self.picks[aid] = {"how": how, "combo": combo.game_text() if combo else None}


def clear(config: dict) -> None:
    config.pop("builder", None)


# -- showing binds --
MOUSE_NAMES = {
    "mouse1": "Left Mouse",
    "mouse2": "Right Mouse",
    "mouse3": "Middle Mouse",
    "mwheel_up": "Wheel Up",
    "mwheel_down": "Wheel Down",
    "maxis_x": "Mouse Left/Right",
    "maxis_y": "Mouse Up/Down",
    "maxis_z": "Mouse Wheel",
}


def bind_text(b: Bind) -> str:
    """ "Left Alt + K", "Left Mouse", "Wheel Up"."""
    names = [key_name(m) for m in b.modifiers]
    t = b.input.lower()
    if t in MOUSE_NAMES:
        names.append(MOUSE_NAMES[t])
    elif t.startswith("mouse") and t[5:].isdigit():
        names.append(f"Mouse {t[5:]}")
    else:
        names.append(key_name(t))
    return " + ".join(names)


def kbm_binds(a: Action | None) -> list[Bind]:
    if a is None:
        return []
    return [b for b in a.binds if b.device in (KEYBOARD, MOUSE) and b.input.strip()]


def kbm_text(a: Action | None) -> str:
    """Every keyboard and mouse bind, or "" when there's none."""
    return ", ".join(bind_text(b) for b in kbm_binds(a))


def key_combo(a: Action | None) -> Combo | None:
    """The first keyboard bind as a combo (the one the builder can change)."""
    for b in kbm_binds(a):
        c = Combo.from_bind(b)
        if c is not None:
            return c
    return None


def mouse_only(a: Action | None) -> bool:
    binds = kbm_binds(a)
    return bool(binds) and all(b.device == MOUSE for b in binds)


# -- essentials --
@dataclass
class Essential:
    action: Action
    now: str  # what it is now: "Left Alt + K", or ""
    default: str  # what the game ships: "N", or ""
    default_combo: Combo | None
    suggested: Combo | None  # a free key, for actions with none now

    @property
    def same_as_default(self) -> bool:
        return self.now == self.default

    @property
    def can_change(self) -> bool:
        """Mouse binds stay as they are: the builder only writes keyboard binds."""
        return not mouse_only(self.action)


def essentials(session: BindSession, sit: Situation) -> list[Essential]:
    actions = [session.action(aid) for aid in sit.essentials]
    actions = [a for a in actions if a is not None]
    need = [a for a in actions if key_combo(a) is None and not mouse_only(a)]
    free = dict(zip([a.id for a in need], session.plan(need, HANDS), strict=True))
    out = []
    for a in actions:
        d = session.default(a.id)
        s = free.get(a.id)
        out.append(Essential(a, kbm_text(a), kbm_text(d), key_combo(d), s.combo if s else None))
    return out


def first_pick(goal: str | None, e: Essential) -> str:
    """What each essential starts on. Fresh: the game's default. Improve: what you have.
    Nothing bound: the suggestion."""
    if not e.can_change:
        return KEEP
    if goal == FRESH and e.default:
        return DEFAULT
    if not e.now:
        return SUGGESTED if e.suggested else KEEP
    return KEEP


# -- the plan --
@dataclass
class Planned:
    situation: str  # situation id
    action: Action
    old: str  # "N", or "" for nothing
    combo: Combo | None  # None clears the keyboard bind
    why: str  # "Default", "Suggested", "Your key", "Voice & Macro Pad", FROM_FILE
    device: str = "keyboard"  # the slot it writes: keyboard, mouse, joystick, gamepad
    instance: int = 1
    new_text: str = ""  # how to show a bind that isn't a keyboard combo

    @property
    def new(self) -> str:
        if self.new_text:
            return self.new_text
        return self.combo.label() if self.combo and self.device == "keyboard" else ""

    def change(self) -> Change:
        return Change(
            self.action.action_map, self.action.name, self.combo, self.device, self.instance
        )


FROM_FILE = "From the file"


def choices_for(data: Situations, answers: Answers) -> list[Choice]:
    out = []
    for sid in answers.situations:
        sit = data.get(sid)
        if sit is not None:
            out.extend(sit.choices)
    return out


def rest_actions(session: BindSession, sit: Situation, taken: set[str]) -> list[Action]:
    """The situation's other actions with no keyboard or mouse bind, that the game's menu
    shows (hidden ones have no name to bind them by)."""
    return [
        a
        for a in session.actions
        if a.action_map in sit.maps and a.id not in taken and a.label_key and not kbm_binds(a)
    ]


@contextmanager
def holding(session: BindSession, planned: list[Planned]):
    """Count the planned keys as taken while more are suggested, then let them go."""
    held = [(p.combo, session.action(p.action.id)) for p in planned if p.combo is not None]
    for combo, a in held:
        session.occupancy.add(combo, a)
    try:
        yield
    finally:
        for combo, a in held:
            session.occupancy.remove(combo, a)


def plan(session: BindSession, data: Situations, answers: Answers) -> list[Planned]:
    """Everything the answers change, in situation order. Suggestions never reuse a key
    another planned change already has."""
    if answers.goal == GROUP:
        return plan_group(session, data, answers)
    if answers.goal == IMPORT:
        from dudecmd.binds.layout_import import plan_import

        return plan_import(session, data, answers)
    out: list[Planned] = []
    sits = [s for s in (data.get(sid) for sid in answers.situations) if s is not None]
    voice_only = answers.goal == VOICE_SET

    # 1. Essentials, as picked.
    if not voice_only:
        for sit in sits:
            for e in essentials(session, sit):
                how, combo = answers.pick(e.action.id)
                how = how or first_pick(answers.goal, e)
                new: Combo | None
                if how == KEEP or not e.can_change:
                    continue
                if how == DEFAULT:
                    if e.same_as_default:
                        continue
                    new, why = e.default_combo, "Default"
                elif how == SUGGESTED:
                    new, why = combo or e.suggested, "Suggested"
                    if new is None:
                        continue
                else:
                    new, why = combo, "Your key"
                    if new is None:
                        continue
                if new == key_combo(e.action) and how != DEFAULT:
                    continue
                out.append(Planned(sit.id, e.action, e.now, new, why))

    # 2. Separate on and off actions, where asked for. Both: the pair goes on the Voice &
    # Macro Pad layer, so voice can say "gear down" without ever raising it.
    taken = {p.action.id for p in out}
    for c in choices_for(data, answers):
        ans = answers.choices.get(c.toggle, TOGGLE)
        if voice_only:
            ans = BOTH
        if ans == TOGGLE:
            continue
        purpose = HANDS if ans == SEPARATE else VOICE
        pair = [session.action(c.on), session.action(c.off)]
        pair = [a for a in pair if a is not None and not kbm_binds(a) and a.id not in taken]
        with holding(session, out):
            picks = session.plan(pair, purpose)
        for a, s in zip(pair, picks, strict=True):
            if s is not None:
                why = "Suggested" if purpose == HANDS else "Voice & Macro Pad"
                out.append(Planned(c.situation, a, "", s.combo, why))
                taken.add(a.id)

    # 3. Everything else, on the Voice & Macro Pad layer.
    for sit in sits:
        ans = SUGGEST_REST if voice_only else answers.rest.get(sit.id, LEAVE)
        if ans != SUGGEST_REST:
            continue
        rest = rest_actions(session, sit, taken)
        with holding(session, out):
            picks = session.plan(rest, VOICE)
        for a, s in zip(rest, picks, strict=True):
            if s is not None:
                out.append(Planned(sit.id, a, "", s.combo, "Voice & Macro Pad"))
                taken.add(a.id)
    return out


def check(session: BindSession, planned: list[Planned]) -> dict[str, str]:
    """Action id -> why its key can't be used: two planned actions that clash, or a key
    the player chose that something else already has (and keeps)."""
    out = {}
    seen: dict[Combo, list[Planned]] = {}
    moved = {p.action.id for p in planned}
    for p in planned:
        if p.combo is None or p.device != "keyboard" or p.why in (FROM_FILE, "Default"):
            continue  # the file's keys and the game's own defaults are theirs to share
        for q in seen.get(p.combo, []):
            if session.contexts is None or session.contexts.can_clash(
                p.action.action_map, q.action.action_map
            ):
                out[p.action.id] = f"{q.action.label} has it too"
                break
        seen.setdefault(p.combo, []).append(p)
        if p.why == "Your key" and p.action.id not in out:
            why = session.reserved.why(p.combo)
            users = session.occupancy.clashes(
                p.combo, p.action.action_map, session.contexts, ignore=p.action.id
            )
            users = [u for u in users if u.action_id not in moved]
            if why:
                out[p.action.id] = why
            elif users:
                more = f" and {len(users) - 1} more" if len(users) > 1 else ""
                out[p.action.id] = f"Already used by {users[0].label}{more}"
    return out


# -- a whole group on one layer (B2) --
def layer_text(layer: frozenset[str]) -> str:
    return "+".join(m for m in MOD_ORDER if m in layer)


def layer_of(text: str | None) -> frozenset[str]:
    return frozenset(t for t in (text or "").split("+") if t)


def group_actions(session: BindSession, data: Situations, gid: str | None) -> list[Action]:
    """The group's actions with no keyboard or mouse bind, that the game's menu shows."""
    g = data.group(gid) if gid else None
    if g is None:
        return []
    return [
        a for a in session.actions if a.action_map in g.maps and a.label_key and not kbm_binds(a)
    ]


def free_on(session: BindSession, layer: frozenset[str], actions: list[Action]) -> list[Combo]:
    """Free keys on a layer for these actions, in the suggester's key order."""
    amap = actions[0].action_map if actions else "default"
    probe = actions[0] if actions else None
    out = []
    for key in CANDIDATE_KEYS:
        combo = Combo(layer, key)
        if not session.reserved.suggestable(combo):
            continue
        if session.occupancy.is_free(
            combo, amap, session.contexts, ignore=probe.id if probe else None
        ):
            out.append(combo)
    return out


@dataclass
class Layer:
    modifiers: frozenset[str]
    free: int
    used: int  # your keybinds already on it

    @property
    def text(self) -> str:
        return layer_text(self.modifiers)


def layers_for(session: BindSession, actions: list[Action], limit: int = 4) -> list[Layer]:
    """Layers to put a group on: two or more modifiers (nobody presses those by hand), with
    room for the whole group, emptiest first."""
    used = session.occupancy.layers()
    out = []
    for layer in all_layers():
        if len(layer) < 2:
            continue
        free = len(free_on(session, layer, actions))
        if free >= max(1, len(actions)):
            out.append(Layer(layer, free, used.get(layer, 0)))
    from dudecmd.binds.suggest import _base

    def rank(x: Layer):
        score, _ = _base(Combo(x.modifiers, "k"), VOICE)
        return (x.used, -score, -x.free, sorted(x.modifiers))

    out.sort(key=rank)
    return out[:limit]


def plan_group(session: BindSession, data: Situations, answers: Answers) -> list[Planned]:
    actions = group_actions(session, data, answers.group)
    layer = layer_of(answers.layer)
    if not actions or not layer:
        return []
    combos = free_on(session, layer, actions)
    sit = data.of_map(actions[0].action_map)
    sid = sit.id if sit else ""
    return [
        Planned(sid, a, "", c, "Voice & Macro Pad") for a, c in zip(actions, combos, strict=False)
    ]


# -- after: voice commands for the new keybinds (step 10) --
def voice_phrases(
    planned: list[Planned], others: dict[str, list[str]], fillers: tuple[str, ...] = ()
) -> dict[str, str]:
    """Action id -> a phrase to say, from the usual phrase suggestions. Skips a phrase
    that's the same as, or close to, one in `others` (command id -> phrases) or one picked
    earlier in this list. Short words are allowed, as in the editor ("wave")."""
    from dudecmd.matching.conflicts import DEFAULT_FILLERS, check_phrases
    from dudecmd.matching.suggest import suggest

    out: dict[str, str] = {}
    pool = {k: list(v) for k, v in others.items()}
    for p in planned:
        for s in suggest(p.action.name, p.action.label):
            if check_phrases("", [s], pool, fillers or DEFAULT_FILLERS):
                continue
            out[p.action.id] = s
            pool[f"new:{p.action.id}"] = [s]
            break
    return out
