"""Record a sequence: turn the keys someone presses into sequence steps.

The keys and mouse buttons come in as HookEvents (the same ones push-to-talk uses). Each
press becomes one step: the action bound to that key in Star Citizen, held as long as it
was held, with the pause before the next press as its "then wait". The person can fine-tune
the timings in the editor afterwards.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from dudecmd.importer.model import MODIFIER_TOKENS, Action
from dudecmd.input.keymap import token_for_scan
from dudecmd.store.commands import ACTION_STEP, MAX_HOLD_MS, SequenceStep
from dudecmd.system.events import HookEvent

MODIFIERS = frozenset(MODIFIER_TOKENS)
HELD_MS = 300  # pressed at least this long: keep it held when played back
# Fingers rarely land together: a modifier that goes down this soon after a key still
# counts as part of it ("Q" then "Left Alt" 40 ms later is Left Alt + Q).
COMBO_MS = 120
MAX_GAP_MS = 10_000  # a longer pause is shortened to this


@dataclass
class Press:
    """One key, button or wheel notch, with the modifiers held at the time."""

    token: str
    modifiers: tuple[str, ...]
    down_t: float  # seconds
    up_t: float

    @property
    def held_ms(self) -> int:
        return max(0, round((self.up_t - self.down_t) * 1000))

    @property
    def name(self) -> str:
        from dudecmd.triggers.joystick import trigger_label

        order = ("lctrl", "rctrl", "lalt", "ralt", "lshift", "rshift")
        mods = sorted(self.modifiers, key=lambda m: order.index(m) if m in order else 9)
        return trigger_label("+".join((*mods, self.token)))


def event_token(e: HookEvent) -> str | None:
    """The keymap token for a hook event, or None for anything we can't play back."""
    if e.kind == "key":
        return token_for_scan(e.scan, e.extended)
    if e.kind == "mouse" and 1 <= e.button <= 5:
        return f"mouse{e.button}"
    if e.kind == "wheel" and e.wheel:
        return "mwheel_up" if e.wheel > 0 else "mwheel_down"
    return None


def presses(events: Iterable[HookEvent], end_t: float | None = None) -> list[Press]:
    """Group raw downs and ups into presses, in the order they started.

    Modifiers (Ctrl, Alt, Shift, left or right, any mix) held while another key goes down
    become part of it: "Left Ctrl + Left Alt + Q". One that goes down within ``COMBO_MS``
    after the key counts too. A modifier pressed and let go on its own is a press of its
    own. Keys still down at the end are let go at ``end_t``.
    """
    held_mods: dict[str, float] = {}
    used_mods: set[str] = set()
    open_keys: dict[str, tuple[float, tuple[str, ...]]] = {}
    out: list[Press] = []
    last_t = 0.0
    for e in events:
        if e.ours or e.injected:
            continue
        token = event_token(e)
        if token is None:
            continue
        last_t = e.t
        if e.kind == "wheel":
            mods = tuple(sorted(held_mods))
            used_mods.update(mods)
            out.append(Press(token, mods, e.t, e.t))
            continue
        if token in MODIFIERS:
            if e.down and token not in held_mods:
                # Just after a key went down: part of that key, as if pressed first.
                late = [
                    k
                    for k, (start, _m) in open_keys.items()
                    if 0 <= (e.t - start) * 1000 <= COMBO_MS
                ]
                for k in late:
                    start, mods = open_keys[k]
                    open_keys[k] = (start, tuple(sorted({*mods, token})))
                    used_mods.add(token)
                held_mods[token] = e.t
            else:
                start = held_mods.pop(token, None)
                if start is not None and token not in used_mods:
                    out.append(Press(token, (), start, e.t))
                used_mods.discard(token)
            continue
        if e.down:
            if token not in open_keys:  # a repeat while held is the same press
                mods = tuple(sorted(held_mods))
                used_mods.update(mods)
                open_keys[token] = (e.t, mods)
        elif token in open_keys:
            start, mods = open_keys.pop(token)
            out.append(Press(token, mods, start, e.t))
    end = end_t if end_t is not None else last_t
    for token, (start, mods) in open_keys.items():
        out.append(Press(token, mods, start, max(start, end)))
    for token, start in held_mods.items():
        if token not in used_mods:
            out.append(Press(token, (), start, max(start, end)))
    out.sort(key=lambda p: p.down_t)
    return out


def drop_stop_click(found: list[Press]) -> list[Press]:
    """The click on Stop is the last left click; it isn't part of the recording."""
    for i in range(len(found) - 1, -1, -1):
        if found[i].token == "mouse1" and not found[i].modifiers:
            return found[:i] + found[i + 1 :]
    return found


def matching_actions(press: Press, actions: Iterable[Action]) -> list[tuple[Action, object]]:
    """Every action bound to exactly this key and modifiers, with the matching bind."""
    want_mods = sorted(press.modifiers)
    out = []
    for a in actions:
        for b in a.binds:
            if b.is_voice_usable and b.input == press.token and sorted(b.modifiers) == want_mods:
                out.append((a, b))
                break
    return out


@dataclass
class Recorded:
    """One recorded press, ready to become a step."""

    press: Press
    choices: list[tuple[Action, object]] = field(default_factory=list)
    hold_ms: int | None = None
    delay_after_ms: int = 0
    overlapped: bool = False  # the next key went down before this one came up

    @property
    def usable(self) -> bool:
        return bool(self.choices)


def build(
    found: list[Press],
    actions: Iterable[Action],
    rank=lambda action, bind: 0,
) -> list[Recorded]:
    """Presses to steps. ``rank`` orders the actions sharing one key (lower first)."""
    actions = list(actions)
    out: list[Recorded] = []
    for i, p in enumerate(found):
        choices = sorted(matching_actions(p, actions), key=lambda ab: rank(*ab))
        r = Recorded(p, choices)
        if p.held_ms >= HELD_MS:
            r.hold_ms = min(p.held_ms, MAX_HOLD_MS)
        if i + 1 < len(found):
            gap = round((found[i + 1].down_t - p.up_t) * 1000)
            r.overlapped = gap < 0
            r.delay_after_ms = max(0, min(gap, MAX_GAP_MS))
        out.append(r)
    return out


def to_steps(recorded: list[Recorded], picks: dict[int, int] | None = None) -> list[SequenceStep]:
    """Steps for the usable presses. ``picks`` maps row -> chosen index in its choices.

    A press with no bound action is skipped, and its pause is added to the step before it
    so the timing of the rest stays the same.
    """
    from dudecmd.pipeline import bind_key

    picks = picks or {}
    steps: list[SequenceStep] = []
    for i, r in enumerate(recorded):
        if not r.usable:
            if steps:
                extra = round(r.press.held_ms) + r.delay_after_ms
                steps[-1].delay_after_ms = min(MAX_GAP_MS, steps[-1].delay_after_ms + extra)
            continue
        action, bind = r.choices[min(picks.get(i, 0), len(r.choices) - 1)]
        steps.append(
            SequenceStep(
                ACTION_STEP,
                action.id,
                bind_key(bind),
                r.hold_ms,
                r.delay_after_ms,
            )
        )
    return steps


def remove(recorded: list[Recorded], rows) -> list[Recorded]:
    """Drop presses (a stray key, say). Their time goes into the wait before them, so
    everything after still happens when it did."""
    gone = set(rows)
    out: list[Recorded] = []
    for i, r in enumerate(recorded):
        if i not in gone:
            out.append(r)
        elif out:
            extra = round(r.press.held_ms) + r.delay_after_ms
            out[-1].delay_after_ms = min(MAX_GAP_MS, out[-1].delay_after_ms + extra)
    if out:
        out[-1].delay_after_ms = 0  # nothing comes after the last one
        out[-1].overlapped = False
    return out
