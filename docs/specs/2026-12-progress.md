# December Spec: Progress and Handoff

Where the work on `docs/specs/2026-12-feature-spec.md` stands. Read this first when picking
the work back up. Updated as each piece lands.

## Started 2026-12-10 (overnight, while Jakob slept)

Jakob asked for everything that doesn't need his approval. The spec gates every epic behind his
sign-off on the Phase 0 audit, so:

- **On `main`** (committed locally, not pushed): the spec, the audit, the draft DESIGN.md
  additions, and the copy lint. None of it changes the app.
- **On their own local branches**, built ahead of the gate so they're ready the moment he
  signs off. Each one is safe to delete if he wants changes.

| Branch | What | State |
| --- | --- | --- |
| `main` | Spec, audit, design additions draft, copy lint | Done |
| `phase0-fixes` | Small Drifted fixes from the audit (D-1, D-3, D-4, D-10, A-1, A-2, A-3) | Done, waiting on sign-off |
| `epic-c-black-hole` | Epic C, all stories except C3 (not needed: see below) and C8 (needs Jakob's screen) | Done, waiting on sign-off |
| `epic-a-core` | Epic A engine, no UI yet: `dudecmd/binds/` (combo, contexts, occupancy, reserved keys, suggestion engine) and the A1 Bind Writer groundwork (text-surgery writer, backups, waiting queue), plus `game_running()` / `keyboard_has_altgr()` in `dudecmd/system/`. 656 tests pass | Engine done; UI not started |
| `gamelog-reader` | D1 groundwork: `dudecmd/gamelog/` (patterns.json marked unverified, parser, contract tracker with dedupe/shares/ends, a tailer that never holds the log open), `tools/check_gamelog.py`, made-up samples. 15 tests | Done; patterns need real logs (Q10) |

## Epic C numbers

Measured offscreen with the old and new code, 5 s hovers:

| | Mean frame | p95 | Worst |
| --- | --- | --- | --- |
| Before (33 ms coarse timer) | 46.9 ms | 52.0 ms | 55.3 ms |
| After (precise, screen rate) | 17.0 ms | 17.4 ms | 18.2 ms |

The whole logo paint is about 0.4 ms at 64 px even at 150% scaling, well under the spec's
1.5 ms, so the layer cache (C3) was skipped. C8 (a screen recording at 100% and 150% on
Jakob's PC) needs him: hover the logo with `DUDECMD_FRAME_STATS=1` set and the log gets the
real numbers.

## Waiting on Jakob

His answers so far are in `2026-12-decisions.md` (audit 1 to 6, the wording, most spec
questions). What's below is what's still open.

1. The audit's section 5 decisions (`docs/audit/2026-12-design-audit.md`).
2. Spec questions Q1 to Q16 (spec section 9). Defaults are being used meanwhile.
3. `dudecmd/binds/contexts.json` is a draft: which action maps can share a combo.
   Unknown maps count as clashing with everything until he reviews it.
4. The suggestion reasons (`WHY` in `suggest.py`) and the writer's error lines are draft
   copy for his approval.
5. A1 needs his in-game demo: write a bind to a copy, launch the game, check it took.
   Save as Layout File needs one real layout he exported from the game.
6. A8 (analyzing his own layers) needs his `actionmaps.xml`; not read yet, per the gate.
7. A few `Game.log` files from hauling sessions, including a shared contract and an
   untracked one (Q10 / D1).
8. Copy lint: 5 strings parked in `tests/copy-allow.txt` for his call.

## Findings worth knowing

- The game's defaults use every F1 to F12, so the F-key rule suggests none of them.
- lctrl, lshift and rshift are bound on their own in the defaults, so layers built on
  them are scored down. Layers in use by default: bare 411, lalt 46, ralt 19, rctrl 13.
- The writer keeps the file's own line endings (CRLF or LF) and reads back byte-exact.
- `epic-a-core` and `gamelog-reader` both add a `[tool.setuptools.package-data]` table
  and a `datas` line in `dudecmd.spec`; merge by hand (keep both entries).
- The Linux helpers (`game_running`, AltGr probe) are untested on real hardware.

## Next steps

1. After the audit sign-off: merge `phase0-fixes`, update DESIGN.md / WRITING.md /
   ARCHITECTURE.md from the decisions, then merge the Epic C branch.
2. Game log: when Jakob shares a few Game.log files (Q10), run
   `python tools/check_gamelog.py <files>`, fix `patterns.json`, swap the made-up
   samples for trimmed real ones, and set `verified` to true. Then wire the tailer to a
   250 ms QTimer (plus a watchdog nudge) and the missing-pattern warning to Diagnostics.
3. Epic A UI: the Suggest a Keybind panel on top of `epic-a-core`, then the Keybind
   Backups page and the Undo bar.
