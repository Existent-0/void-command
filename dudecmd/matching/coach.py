"""Phrase coach: practical tips drawn from what the Diagnostics page has heard this session.

Pure logic so it can be tested without a window. Each tip may carry one fix the user can
apply with a click (adding what was heard as another phrase). Every tip has a stable key,
so the user can dismiss it for now or for good and it won't come back.
"""

from __future__ import annotations

import statistics
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from dudecmd.matching.conflicts import check_phrases, short_word_warning
from dudecmd.matching.normalize import normalize

NEAR_MISS_MIN = 55.0  # below this, what was heard probably wasn't meant for that command
ALIKE_GAP = 8.0  # a runner-up this close behind the winner means two commands sound alike
SLOW_MS = 900.0
MAX_TIPS = 4


@dataclass(frozen=True)
class Tip:
    text: str
    # ("add_phrase", command id, phrase) or None
    fix: tuple[str, str, str] | None = None
    fix_label: str = ""
    key: str = ""  # stays the same for the same advice, for dismissing it


def coach(
    entries: Iterable,
    phrases: dict[str, list[str]],
    label_of: Callable[[str], str],
    fillers: tuple[str, ...] = (),
    dismissed: Iterable[str] = (),
) -> list[Tip]:
    """Tips for the latest attempts, most useful first. `phrases` is every command's and
    sequence's phrases by id; `label_of` names a command id."""
    entries = list(entries)
    dismissed = set(dismissed)
    tips: list[Tip] = []
    used = {normalize(p, fillers) for ps in phrases.values() for p in ps}

    # 1. Near misses: what you said came close to a command but didn't run it.
    seen: set[tuple[str, str]] = set()
    for e in reversed(entries):
        heard = (e.transcript or "").strip().rstrip(".!?")
        cid = getattr(e, "command_id", None)
        if getattr(e, "accepted", False) or not heard or not cid or e.score < NEAR_MISS_MIN:
            continue
        norm = normalize(heard, fillers)
        if not norm or norm in used or (cid, norm) in seen:
            continue
        seen.add((cid, norm))
        key = f"near:{cid}:{norm}"
        if key in dismissed:
            continue
        others = {k: v for k, v in phrases.items() if k != cid}
        if any(c.blocking for c in check_phrases(cid, [heard], others, fillers)):
            continue
        name = label_of(cid)
        tips.append(
            Tip(
                f"“{heard}” came close to {name} ({e.score:.0f}% match) but didn't run it. "
                "If that's how you naturally say it, add it as another phrase.",
                ("add_phrase", cid, heard.lower()),
                f"Add “{heard.lower()}” to {name}",
                key,
            )
        )
        if len(seen) >= 2:
            break

    # 2. Two commands that sound alike to the recognizer.
    pairs: set[frozenset] = set()
    for e in reversed(entries):
        cid, rid = getattr(e, "command_id", None), getattr(e, "runner_up_id", None)
        if not cid or not rid or cid == rid:
            continue
        if e.score - getattr(e, "runner_up_score", 0.0) > ALIKE_GAP:
            continue
        pair = frozenset((cid, rid))
        key = "alike:" + "|".join(sorted(pair))
        if pair in pairs or key in dismissed:
            continue
        pairs.add(pair)
        tips.append(
            Tip(
                f"{label_of(cid)} and {label_of(rid)} sound alike "
                f"({e.score:.0f}% and {e.runner_up_score:.0f}%). Giving one of them a phrase "
                "that starts differently will make both more reliable.",
                key=key,
            )
        )
        break

    # 3. Nothing heard.
    silent = [e for e in entries[-10:] if not (e.transcript or "").strip()]
    if len(silent) >= 2 and "silent" not in dismissed:
        tips.append(
            Tip(
                "A few attempts didn't pick up any words. Watch the microphone level while "
                "you speak, and keep holding push-to-talk until you've finished the phrase.",
                key="silent",
            )
        )

    # 4. Slow commands.
    lat = [e.latency_ms for e in entries if getattr(e, "ok", False) and e.latency_ms]
    if len(lat) >= 3 and statistics.median(lat) > SLOW_MS and "slow" not in dismissed:
        tips.append(
            Tip(
                "Commands are taking a while to reach the game. The Light model in Settings "
                "› Dictation › Speech Recognition is quicker, and usually just as accurate for "
                "short phrases.",
                key="slow",
            )
        )

    # 5. Short single-word phrases.
    for cid, ps in phrases.items():
        short = next(
            (
                p
                for p in ps
                if short_word_warning(p, fillers) and f"short:{cid}:{p}" not in dismissed
            ),
            None,
        )
        if short:
            tips.append(
                Tip(
                    f"“{short}” ({label_of(cid)}) is a short, single word, and those can fail "
                    "to match consistently. A two- or three-word phrase is more reliable.",
                    key=f"short:{cid}:{short}",
                )
            )
            break
    return tips[:MAX_TIPS]
