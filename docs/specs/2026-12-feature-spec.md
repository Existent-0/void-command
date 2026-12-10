# Void Command: Feature Spec, December 2026

**Owner:** Jakob (Existent-0) · **Repo:** `Existent-0/void-command` · **Baseline:** v0.14.2 (`c4941a4`)
**Audience:** Claude Code, working in this repository.
**Suggested location in the repo:** `docs/specs/2026-12-feature-spec.md`

---

## 0. Instructions for Claude Code (read first)

You're picking up six pieces of work for Void Command. Jakob described them loosely; this
document turns them into epics with stories, acceptance criteria, and the order to build
them in. **Don't start any epic until Phase 0 is done and Jakob has signed off on it.**

The six epics:

| Epic | Working name | Size | Depends on |
|---|---|---|---|
| C | Smoother, slower black hole (logo hover) | Small | Phase 0 |
| A | Suggest a Keybind (free keyboard binds for Unbound actions) | Medium | Phase 0, Bind Writer (A1) |
| B | Keybind Builder (guided keybind wizard) | Large, multi-release | A |
| D | Contract Board (hauling contract tracker + overlay) | Large | Phase 0, Overlay System (3.5) |
| E | Notepad (rich-text note overlays) | Medium | Phase 0, Overlay System (3.5) |
| F | Price Check (UEX prices and player trade rates) | Medium | Phase 0, Overlay System (3.5) |

Build order: **Phase 0 → C → A → Overlay System (3.5) → E → D → F → B.** Jakob's
email to UEX runs alongside; build F as if they've agreed. C is a fast win
that also proves the audit process works. A builds the Bind Writer that B needs. The
Overlay System comes before E and D because both add overlays that must work alongside the
three that exist. E is the simpler of the two, so it proves the system before D leans on it.
B is the biggest and least defined, so it goes last and ships in slices.

### How to work

1. **Phase 0 first** (section 2). Scan the app, write down its identity and patterns, check
   them against `docs/DESIGN.md`, `docs/WRITING.md`, `docs/ARCHITECTURE.md`, and
   `docs/OCR.md`, fix what doesn't match, and add the new shared patterns (section 3)
   before any feature uses them. **Stop and show Jakob the audit report.**
2. For each epic, plan in plan mode, then build story by story. Each story ends with green
   `pytest` and `ruff`, a screenshot sweep of every screen it touched (DESIGN.md §10:
   normal theme, plus High Contrast with larger text), and updates to the guide, CHANGELOG,
   and What's New per `docs/WHATS_NEW.md`.
3. **Stop and ask Jakob** at every gate marked 🛑. Everywhere else, take the default in
   section 9 and say which one you took in the PR or commit message.
4. Anything you learn from a bug becomes a rule in DESIGN.md §3 and, when it can be
   measured, a test in `tests/test_design.py`. That's the existing house rule. Keep it.
5. **Every word a player sees follows section 0A.** Jakob treats this as the most important
   rule in this document. Read 0A before writing a single label.

---

## 0A. How everything in the app should sound (highest priority)

**Jakob's standard, in his words: no AI slop.** The voice already in Void Command, set out in
`docs/WRITING.md` and visible in the app's current text, is the voice he wants everywhere:
every label, hint, warning, tour card, wizard page, guide section, changelog line, and error.
He's said the existing wording is very close to exactly how he wants things to sound.
Matching it is not a polish step at the end. It's part of the definition of done for every
story, and a story with off-voice text isn't finished.

### Copy the voice that's already there

These lines from the app are the model. New text should read like the same person wrote it:

> Leave this on so a misheard command never types into another window.

> Skipped, so “uh, landing gear please” still works.

> Puts this page back the way it started. Nothing changes until you press Save.

> Light is fastest and suits most people.

> Checks GitHub when Void Command starts. Nothing downloads until you click Update.

What they have in common: they say what happens, in game terms, in one short sentence. They
answer the question the player actually has (what will this do to me?) and stop. No selling,
no explaining how it's built, no padding.

### When a setting gets a description, and when it doesn't

Don't describe what the name already says. A description has to earn its line by answering
one of these, and only these:

1. **What happens that the name can't say.** "Nothing downloads until you click Update."
2. **When it applies, if that's not obvious.** "Works with the game in Borderless or
   Windowed mode."
3. **What it costs or risks.** "Shorter pauses run faster but can…"
4. **What to pick if you're unsure.** "Light is fastest and suits most people."

If none of the four applies, the control gets no description. A switch called "Show the
Contract Strip" needs nothing under it. "Shows the contract strip on screen" under it is
exactly the slop Jakob doesn't want. If a name only makes sense after reading its
description, fix the name (WRITING.md §3).

Same logic for dialogs, wizard pages, and tour cards: one or two sentences that tell the
player something they'd otherwise get wrong or wonder about. Never a sentence that tells them
a feature exists or is great.

### Never

Everything in WRITING.md §2, plus these patterns that give away generated text:

- Openers that announce: "Here you can…", "This page lets you…", "Use this to…",
  "Welcome to…" (outside the existing tour welcome), "Get started by…".
- Hype and filler: "seamless", "powerful", "effortless", "enhance", "elevate", "unlock",
  "streamline", "take your X to the next level", "with ease", "in just a few clicks".
- Tidy triples for rhythm, and paired adjectives ("quick and easy", "clean and simple").
- Reassurance nobody asked for: "Don't worry", "No problem", "You've got this", "Great!".
- Restating the label, or describing the control instead of the result ("Toggle to
  enable notes").
- Em-dash asides in UI text, exclamation marks, emoji in sentences (WRITING.md §2).
- Talking about Void Command as "we" or "I".

### How copy gets checked

1. **Write it in the voice first,** then run WRITING.md §5 out loud.
2. **A copy table in every PR or story summary:** each new or changed string, where it
   appears, and for each description, which of the four reasons above it answers. Jakob
   reads this table. 🛑 He approves the copy for each epic before its release.
3. **A copy lint test** (`tests/test_copy.py`): scan the UI modules, the guide, the tour,
   and the changelog for the banned words and patterns above and in WRITING.md §2, plus
   "…" at the end of a button and "macro" in player-facing text. A hit fails the build.
   Keep the word list in one data file so Jakob can add to it.
4. **Wording Jakob wrote stays exactly as he wrote it**, even where it breaks a rule here
   (WRITING.md §4).
5. **Strings in this spec are working drafts.** Where this document shows example text
   (labels, warnings, card text), treat it as a placeholder that shows intent. Rewrite it
   in the app's voice; don't paste it in.

---

### Non-negotiables already in the repo (don't break these)

- Platform code lives only in `dudecmd/system/` (`__init__.py` lists it, `windows.py` and
  `linux.py` provide it). Two tests enforce this.
- Colors come only from the palette (`PALETTE`, including derived shades). No new hex values
  in widgets.
- Nothing redraws at rest (`test_nothing_redraws_while_the_window_sits_idle`).
- Recognition, input, importing, and OCR run off the UI thread.
- "Sequences", never "macros". "Commands" are phrases you say. Never suggest F13–F24.
  `keymap.py` leaves them out because Star Citizen can't bind them.
- OCR stays off by default, only reads the game window while it's in front, and paints over
  Void Command's own overlays before reading (`service.overlay_windows`).
- Reduce Motion turns animations off. High Contrast and text size work everywhere.
- Void Command never injects automated keystrokes the player didn't ask for. Voice commands
  and Sequences press keys because the player asked them to; nothing in these epics adds
  presses on its own.
- MIT license. **Don't copy code from GPL projects** (section 7.9 names one). Reading
  their docs to understand game behavior is fine. Copying their code isn't.

---

## 1. Context: what Void Command is today

Python 3.12, PySide6, faster-whisper, RapidFuzz, SDL2 (joysticks), onnxruntime (OCR), with
PyInstaller, Inno Setup, and AppImage packaging. The parts these epics touch:

| Area | Files | What matters here |
|---|---|---|
| Game import | `dudecmd/importer/*` | Reads `defaultProfile.xml` and `global.ini` from `Data.p4k`, plus the player's `actionmaps.xml`. Watches `actionmaps.xml` with watchdog. Actions have `status` Ready / Needs Key (`joystick_only`) / Unbound. |
| Bind model | `importer/model.py` | `Bind(device, instance, input, modifiers, activation_mode, multi_tap, source, slot)`. `MODIFIER_TOKENS = lalt ralt lctrl rctrl lshift rshift`. |
| Keys | `input/keymap.py`, `input/display_names.py` | Scan-code table. F13–F24 left out on purpose. |
| Capture | `triggers/capture.py`, `triggers/joystick.py` | Captures the next key, mouse, or joystick button. Joysticks go through SDL2. |
| Commands UI | `ui/commands_tab.py` | Category dock, action list with filters (including Unbound), `CommandEditor` dock. |
| First-run wizard | `ui/wizard.py` | `QWizard` with the app's own heading style (`_Page`). |
| Tour | `ui/tour.py` | `STOPS` tuple; one stop can `turn_on` a feature. |
| Overlays | `ui/overlay.py` | Click-through, never takes focus; arrange mode takes the mouse; 3 overlays (results, messages, Mining Signatures). |
| OCR | `dudecmd/ocr/*`, `docs/OCR.md` | PP-OCRv5 mobile ONNX. `grab_game_window`, `Ocr.read`, `best_match`, `find.text_at`. Windows only. |
| Macro Pad | `dudecmd/streamdeck/*` | Stream Deck / Stream Dock plug-in. Keybind buttons need keyboard binds. |
| Logo | `ui/widgets/logo_menu.py`, `ui/icon.py` | The black hole menu button (Epic C). |
| Settings | `ui/settings.py`, `widgets/settings_rows.py` | `SettingsGroup` / `SettingRow` / `Switch`. |

README (line 38) promises: *"It only ever reads the game's files and never changes your
install or your binds."* ARCHITECTURE.md says the same. **Epics A and B change this
promise.** Section 3.2 covers how to do it safely and honestly.

---

## 2. Phase 0: Design Audit (do this before any feature)

Jakob wants the app's current identity understood and written down so that the new
features come out looking and behaving like they always belonged. Docs drift; check them
against the code, not the other way round.

### 2.1 Steps

1. **Inventory the UI.** Walk every window, tab, dock, dialog, settings page, overlay,
   wizard page, and tour stop. For each one, record the components used, which
   `objectName`s style them, their states, their spacing against the 4 px grid and
   `metrics.py`, motion (durations, easing, Reduce Motion behavior), and wording patterns.
   Build it from code and screenshots together (`ui/` plus running the app offscreen with
   the sample game files in `tests/samples`).
2. **Abstract the identity.** Write a one-page "What Void Command feels like": the
   crewmate voice, dark void with royal-purple accents, flat edge-to-edge panels, one
   primary action per panel, quiet at rest, motion that's short and purposeful, the black
   hole as the signature mark. Pull it from what the code actually does. Note anything the
   code does consistently that the docs never mention (an unwritten rule). Those are
   candidates for the docs.
3. **Compare against the docs.** For every rule in DESIGN.md §1–§10 and WRITING.md §1–§5,
   mark it **Holds**, **Drifted** (code breaks the rule), **Stale** (the rule is out of
   date and the code is right), or **Unwritten** (code pattern with no rule). Check
   ARCHITECTURE.md's layout and pipeline against the tree too. For example, `ocr/` and
   `sequences/` exist but ARCHITECTURE.md's layout list doesn't mention `ocr/`.
4. **Write `docs/audit/2026-12-design-audit.md`** with the inventory summary, the identity
   page, and a table of every finding: rule, status, where, proposed fix (code or doc), and
   risk.
5. 🛑 **Gate: show Jakob the audit.** He decides each Stale/Unwritten item (adopt into the
   docs, or change the code). Don't rewrite his wording; WRITING.md §4 says wording the
   owner wrote stays as written.
6. **Fix.** Small Drifted items get fixed in code now, each with a test if it can be
   measured. Larger ones become issues. Update the docs so they match.
7. **Add the new shared patterns** from section 3 to DESIGN.md (and WRITING.md where they
   involve words), with tests where they can be measured. Every epic below depends on them.

### 2.2 Done when

- Audit report merged; every finding is closed or has an issue.
- DESIGN.md has new sections for multi-step flows, writing to game files, interactive
  overlays, and reading the game log (section 3).
- `tests/test_design.py` covers any new measurable rule (for example, an interactive
  overlay's edge contrast, or wizard footer button order).
- `pytest` and `ruff` are green on Windows and Linux CI.

---

## 3. New shared patterns (add to DESIGN.md in Phase 0)

These five come up across several epics. Define each once so the epics reuse it instead of
inventing their own.

### 3.1 Multi-step flows ("Builder" pattern)

The first-run wizard (`ui/wizard.py`) already uses `QWizard` with the app's own heading
style. Generalize it into a reusable shell for the Keybind Builder and anything after it:

- A step label (`statCaption`, "Step 2 of 6"), a `title`, and a `subtitle`, exactly like `_Page`.
- One question per page. Choices as chips or segments (DESIGN.md §6.3), or **choice cards**
  (a new component: `cardTitle`, one-line `muted` explanation, optional small illustration,
  `accent_tint` + `accent` edge when picked) when each choice needs a sentence to explain it.
- Footer, bottom right: Back, then the `#primary` Next/Apply. Primary stays disabled until
  the page has an answer. Skip is a `#rowLink` on the left when a step is optional.
- **Remember the answers** so a closed builder reopens where it left off (`config["builder"]`).
- **Nothing is written until the final review page.** Every page before that only gathers
  answers. The review page shows the full set of changes (section 3.2) and is the only
  place with Apply.
- Esc asks before throwing answers away, but only if there are any.
- Keyboard: Enter means Next when it's enabled. Every choice is reachable with Tab and arrows.
- Motion: pages slide 14 px and fade (the same numbers as the tab change, 200 ms); Reduce
  Motion just switches.

### 3.2 Writing to the game's files ("Bind Writer")

The first time Void Command changes a game file. It gets one module, one set of rules, and
no other code path that writes to Star Citizen's folder.

**Where:** `dudecmd/binds/writer.py` (new package `dudecmd/binds/`). Platform-specific bits
(is the game running) go in `dudecmd/system/`.

**Rules:**

1. **Only `actionmaps.xml`, and only `<rebind>` elements and `<options>` children for
   inversion and curves.** Never `Data.p4k`, never `user.cfg`, never anything else in the
   install. Exception: Save as Layout File (rule 9) writes a new file into
   `Controls/Mappings/` and never touches an existing one there.
2. **Never while the game is running.** Star Citizen holds its binds in memory and writes
   `actionmaps.xml` back when the binds change or the game closes, so an edit made while
   it runs gets overwritten. Add `system.game_running() -> bool` (Windows: look for
   `StarCitizen.exe`; Linux: look for it under Wine/Proton in `/proc`). While the game
   runs, changes go into a **pending queue** (`config["pending_binds"]`) and the UI says
   "Applies when Star Citizen closes". When the process exits, wait until the file has been
   quiet for 3 s, then apply.
3. **Back up first, every time.** Before each write, copy the current file to
   `<app data>/bind-backups/<channel>/actionmaps-<UTC timestamp>.xml`. Keep the last 30 and
   the very first backup ever taken ("Original"). Settings gets a **Keybind Backups** page:
   a list of backups with time and a short summary ("Added 3 keybinds"), plus Restore (one
   click, with confirmation). Restoring also takes a backup first.
4. **Smallest possible change.** Parse, change only the target `<action>` children, and
   write back preserving element order, attribute order, and whitespace as far as
   ElementTree allows. Write to a temp file in the same folder, `fsync`, then
   `os.replace`. If parsing fails, write nothing and say why.
5. **Check before writing.** Reparse the result with the existing `importer/actionmaps.py`
   and check that each intended change reads back exactly and nothing else changed (diff
   the parsed rebinds before and after). If anything else changed, roll back and report it.
6. **Show the changes before applying.** A review list in the player's words: action name
   (in-game label), old bind → new bind, device. Nothing technical.
7. **Undo.** After an apply, the status bar shows "3 keybinds added. Undo" for 30 s. Undo
   restores the backup taken just before.
8. **Channel aware.** LIVE, PTU, EPTU, and TECH-PREVIEW each have their own
   `USER/Client/0/Profiles/default/actionmaps.xml`. Write only to the channel the player
   has picked (`importer/channel.py`).
9. **Save as Layout File.** Instead of applying, the player can save the changes as
   `Controls/Mappings/layout_VoidCommand_<name>_exported.xml` to load in game (Options ›
   Keybindings › Advanced Controls Customization › Control Profiles) or share with
   friends. Warn plainly that loading a full profile in game replaces the current binds,
   and that the game has had a long-standing bug where loading a profile over an existing
   one clears some MFD binds. Direct apply (rules 2–5) is the recommended path; the layout
   file is for sharing.
10. **Honest copy.** Update README line 15 and line 38, ARCHITECTURE.md ("Reading the
    Game's Keybinds"), the guide, and `PRIVACY_POLICY.md` if it says anything about game
    files. Suggested meaning (Jakob words it): *Void Command reads your keybinds and never
    changes them on its own. If you ask it to add or change a keybind, it shows you what
    will change, backs up your keybinds first, and can put them back.* 🛑 Jakob approves
    the final wording.

**Learn the format from the game itself, not from memory.** Before writing B's joystick
parts, record real diffs. Back up `actionmaps.xml`, change one thing in the game's keybind
menu (bind an axis, invert it, change a curve, set an activation mode, add a joystick
button), close the game, diff the file. Save the before/after pairs in
`tests/samples/writer/` as fixtures. Ask Jakob to do the in-game half when you can't.

### 3.3 Interactive overlays

Today every overlay is click-through and never takes focus, except in arrange mode. The
Contract Board needs one the player can click. Rules:

- **Two states:** *passive* (click-through, never focused, like today) and *interactive*
  (takes the mouse, shows a 1 px `accent` edge and a small "Esc or <hotkey> to return"
  hint). A hotkey toggles between them. Esc returns to passive.
- **Interactive never steals the game's keys by surprise.** Entering interactive is always
  something the player did (hotkey or voice). Leaving it puts focus back on the game
  window (`system` helper).
- **Automatic timeout:** an interactive overlay goes passive after 20 s with no mouse
  movement over it, so a forgotten board doesn't eat clicks mid-fight.
- Same arrange mode, look settings, and Overlay Preferences group as the existing overlays.
- Reuse the drag-by-the-grip list (DESIGN.md §5) for reordering, including the lift,
  shadow, landing spot, and Esc.
- Masked out of OCR reads like the other overlays (add it to `service.overlay_windows`).

### 3.4 Reading the game log

Epic D reads `Game.log`. Like the binds importer, this is read-only, shared access, and
tolerant:

- `dudecmd/gamelog/` package: a tailer (watchdog plus a polled tail every 250 ms, shared
  read so the game is never blocked; handles the file being recreated on launch) and a
  parser that turns known lines into typed events.
- **Patterns live in data, not code** (`gamelog/patterns.json`, versioned), so a game patch
  that changes a line can be fixed by editing data. On startup, if no line has matched a
  pattern the app expected to see in the first N minutes of a session, record a quiet
  warning for Diagnostics instead of failing.
- A `tools/check_gamelog.py` tool that runs the parser over saved logs (the game keeps old
  ones in `logbackups/`) and reports which patterns matched, to run after each patch, the
  same way `tools/check_signatures.py` works for mining.
- Sample logs in `tests/samples/gamelog/` with personal handles replaced.
- Never send log contents anywhere. Never write to the log folder.

### 3.5 The Overlay System (many overlays at once)

Today there are three overlays (Command results, Custom Messages, Mining Signatures), each
arranged on its own. Epics D and E add the Contract Strip, the Contract Board, and any
number of notes. Every overlay has to work at the same time as every other one, so build the
shared layer first, as its own story set (**O1–O6**), before E and D.

**Decision: keep each overlay as its own window, and manage them as one system.** Separate
windows are already proven here (click-through, own placement, own look), they fail
independently, and players want different things in different places. What gets confusing
with five or six overlays isn't the windows; it's arranging, hiding, and clicking them one
at a time. So the system fixes those:

- **O1. One registry.** `dudecmd/ui/overlays/manager.py` knows every overlay: its kind,
  window, saved geometry, passive or interactive, visible or not. Everything below goes
  through it. `service.overlay_windows` (the OCR mask) reads from it, so a new overlay is
  masked from OCR automatically, never by hand.
- **O2. Arrange All.** One mode that shows every overlay at once with its handles and name,
  so the player lays out the whole screen in one go. Edges snap to each other and to the
  screen edges (8 px), overlays can't be dropped on top of each other without a clear
  warning edge, and Esc or Done saves all of them. Settings › Overlays gets an **Arrange
  All** button above the per-overlay ones. The per-overlay arrange stays.
- **O3. One key for clicking.** A single **Overlay Focus** hotkey (and phrase) makes every
  interactive overlay clickable at once (notes, the Contract Board), per section 3.3, and
  the same key or Esc puts them all back to click-through and returns focus to the game.
  Players learn one key, not one per overlay.
- **O4. Hide All.** One hotkey and phrase hides every overlay, and again brings back the ones
  that were showing. For screenshots, streaming, or a busy fight.
- **O5. Layouts.** Save the current arrangement as a named layout ("Hauling", "Mining") and
  switch between them from Settings, the tray menu, a hotkey, or a phrase ("hauling
  layout"). A layout stores which overlays show, where, and their size, and nothing else.
- **O6. Stacking and screens.** Interactive overlays sit above passive ones; the one being
  used comes to the front. Multi-monitor and DPI changes are handled once, here: an overlay
  whose screen disappears moves to the main screen instead of vanishing.

**Later, only if players ask for it:** a **Dock** option that joins chosen overlays into one
panel (stacked or tabbed). Don't build it now. Leave the manager able to support it.
🛑 Jakob confirms the decision (Q12).

---

## 4. Epic C: A Slower, Smoother Black Hole

### 4.1 What Jakob asked for

The logo's black hole (top left, also the menu button) breathes on hover. He wants it 50%
slower to grow, and very smooth. Today it looks slow and choppy. It's an easter egg, but it
should feel premium. It only animates on hover (and should keep going while its menu is
open), so it mustn't cost anything at rest.

### 4.2 Likely causes of the choppiness (confirm by measuring)

From `ui/widgets/logo_menu.py` and `ui/icon.py`:

1. **A coarse 33 ms `QTimer`** (about 30 fps). Qt's default `CoarseTimer` can drift by about
   5%, and Windows timers fire on roughly 15.6 ms ticks unless something raises the
   resolution, so frames land unevenly (often alternating 31 and 47 ms). That reads as
   judder.
2. **A new `QPixmap` and a new `QIcon` every frame, then `setIcon`.** `QToolButton` then
   draws the icon through the style. With fractional display scaling (125%, 150%),
   `int(self._size * dpr)` truncates, so the style may rescale the pixmap every frame,
   which shimmers. Building a `QIcon` each frame also churns Qt's icon cache.
3. **Whole-icon repaint per frame**, including the radial gradients and 16 infall streaks ×
   7 segments, even though the tile and haze never change.
4. **The menu is `InstantPopup`.** Opening it sends a `leaveEvent`, so the breath dies
   while the menu is open, though Jakob expects it to stay alive while clicked.

### 4.3 Stories

**C1. Measure first.** Add a debug-only frame timer (env var `DUDECMD_FRAME_STATS=1`) that
logs frame intervals (mean, p95, worst) and paint time for the logo. Record numbers at
100%, 125%, and 150% scaling before changing anything. Keep the tool.

**C2. Paint directly, at the right resolution.** Replace the pixmap → `QIcon` → `setIcon`
path with a `paintEvent` on the button (still a `QToolButton`, so the menu, focus, tooltip,
and accessibility stay the same). Paint in logical coordinates with float geometry and let
`QPainter` handle device pixel ratio. No integer truncation anywhere in the animated path.

**C3. Cache what doesn't move.** Pre-render the tile, the haze, and the back half of the
disk into a cached pixmap at exact device size (key: size, dpr). The glow's brightness
(`lit`) can be applied with painter opacity over a cached glow layer. Draw only the
changing parts each frame: hole scale, the disk's scale, and the infall streaks. Target:
**≤ 1.5 ms paint per frame** on Jakob's PC at 150% scaling.

**C4. Smooth timing.**
- Use `Qt.TimerType.PreciseTimer`, with the interval set from `QScreen.refreshRate()` of
  the screen the window is on (cap at 120 Hz, floor at 60).
- Compute every value from elapsed time (`time.monotonic()`), never from frame count, so a
  late frame doesn't slow the motion. This already mostly holds. Keep it.
- Ask for an update with `update()` and let Qt coalesce, rather than forcing repaints.

**C5. Slower breath, better curve.**
- `CYCLE_S`: 9.0 → **13.5** s (50% slower).
- **Decouple the infall swirls** from the breath. Today `PACE = 6.0 / CYCLE_S`, so slowing
  the breath slows the swirls too. Pin the swirl speed to what it is now (`INFALL_PACE =
  6.0 / 9.0`) unless Jakob wants them slower too (open question Q1).
- Replace `sin²` with a breath curve that feels more alive: inhale 40% of the cycle (ease-in-out
  cubic), hold at the top 10%, exhale 40% (ease-in-out sine, slightly softer), rest 10%.
  Keep the function pure (`breath_amount(t) -> 0..1`) with a test pinning its key points
  (0 → 0, 0.4–0.5 → 1, 1 → 0, continuous, monotonic in each segment). Put the segment
  fractions in constants so Jakob can tune them.
- When the pointer leaves, don't snap the breath. Ease it back to rest over 600 ms from
  wherever it is (the glow already eases; the swell should too).

**C6. Alive while the menu is open.** Treat "menu open" as hovered. Hook the menu's
`aboutToShow` / `aboutToHide`.

**C7. Still costs nothing at rest.** The timer stops once the glow and the swell are both
back to zero. Extend `test_nothing_redraws_while_the_window_sits_idle` to cover the logo
after a hover-and-leave. Reduce Motion: glow only, no breath, no swirls (as today).

**C8. Check by eye.** Record a short screen capture at 100% and 150% scaling, before and
after, for Jakob. Compare frame stats from C1.

### 4.4 Done when

- p95 frame interval within 2 ms of the display's refresh interval; no frame over 2× the
  interval during a 30 s hover on Jakob's PC.
- Paint ≤ 1.5 ms per frame at 150%.
- Zero timer activity at rest, proven by test.
- One breath takes 13.5 s; swirl speed unchanged (unless Q1 says otherwise).
- CHANGELOG line in the house voice (for example, "The black hole breathes slower and
  smoother.").

---

## 5. Epic A: Suggest a Keybind

### 5.1 What Jakob asked for

When a player is on an **Unbound** action, Void Command suggests a keyboard bind that isn't
taken, built from modifier layers (L/R Ctrl, L/R Shift, L/R Alt) plus a key, so players can
start stacking layers and build a better profile. Be careful with F keys, since some always
do something in the game. Jakob's own keybinds show good patterns for this. Players should
find out Void Command can do this before they have to discover it themselves (tour, or a
clear prompt on Unbound actions).

This matters most for Void Command's own reason to exist: a voice command can only press
an action that has a keyboard bind. Today an Unbound action with commands just sits there
until the player goes into the game and binds it.

### 5.2 Stories

**A1. Bind Writer.** Build section 3.2 in full: `dudecmd/binds/writer.py`,
`system.game_running()`, the pending queue, backups, Keybind Backups settings page, Undo,
reparse check, Save as Layout File. Tests with fixtures:
- adds a rebind to an action with none; to an action whose `<actionmap>` doesn't exist yet;
  to an action that has a cleared slot (`kb1_ `);
- keeps every other element byte-for-byte where possible (golden-file tests);
- refuses to write while the game runs and queues instead;
- rolls back when the reparse check finds an unexpected change;
- restores a backup, and backs up before restoring.

🛑 **Gate:** demo A1 to Jakob (apply, check in game, undo, restore) before building on it.

**A2. Who's using what (occupancy map).** `dudecmd/binds/occupancy.py` builds, from the
current `ActionIndex`, every keyboard combo in use: (modifiers set, key) → list of actions,
with each action's map. Include default binds that the player hasn't overridden, because
they're still active.

**Contexts.** The same key can mean different things in different action maps (on foot
versus in a pilot seat). Default to **strict**: a combo used anywhere counts as taken.
Offer a setting, off by default, "Reuse keys from other situations", backed by a curated
context table (`binds/contexts.json`) that lists which action maps can be active at the same
time (for example, all `spaceship_*`, `seat_general`, `vehicle_general` together; `player`
on-foot maps together; UI maps like `ui_textfield` never). 🛑 Jakob reviews the table, since
getting it wrong creates real conflicts in game.

**A3. Keys that are never suggested.** `binds/reserved.py`, built from data, with a short
reason for each so the UI can explain:
- Always: Esc, `grave` (the game console), Print Screen, Windows keys, Menu key, Num Lock,
  Scroll Lock, Pause.
- OS combos: Alt+Tab, Alt+F4, Alt+Esc, Ctrl+Esc, Ctrl+Shift+Esc, Ctrl+Alt+Del, Alt+Enter
  (and anything else Windows or common desktops grab; check the Linux side too).
- **F1–F12:** never suggest a bare F key. Suggest an F key with modifiers only when no
  default anywhere in `defaultProfile.xml` uses that F key in any form, and rank them last.
  Build this list from the game data on each import, not by hand, so it stays right after
  patches. Add Jakob's knowledge on top (Q4).
- F13–F24: never (already a house rule).
- **AltGr:** on layouts with AltGr (German, French, Polish, and others), Right Alt sends
  Ctrl+Alt. If `system.keyboard_has_altgr()` is true, don't suggest `ralt` combos, and
  explain why in the UI. Add that helper to `dudecmd/system/`.
- Push-to-talk, Abort, and Mute hotkeys Void Command itself uses.

**A4. The suggestion engine.** `binds/suggest.py`, pure functions, fully unit-tested.

Input: the action, the occupancy map, reserved keys, settings, and a purpose (*Hands*: for
pressing yourself, or *Voice & Macro Pad*: only voice and the Macro Pad will ever press it).
Output: a ranked list of up to 5 suggestions, each with a short reason in plain words.

Scoring (tunable weights in one place):
1. **Free** in the chosen context mode (hard filter).
2. **Fits the purpose.**
   - *Hands:* fewer modifiers first; left-hand keys when the right hand is on the mouse
     (keyboard-and-mouse players); keys near the action's siblings.
   - *Voice & Macro Pad:* deliberately awkward combos nobody presses by accident (two or
     three modifiers, right-side modifiers, numpad, rare keys). Comfort doesn't matter.
3. **Family resemblance.** If sibling actions in the same category already use one base key
   or one modifier layer, prefer staying in that family. Example: shields front/back/left/right
   on numpad 8/2/4/6 → a new shields action suggests another numpad key with the same
   modifiers.
4. **Pairs travel together.** Increase/Decrease, Next/Previous, Up/Down, On/Off
   (recognize them from action names and labels, for example `_increase`/`_decrease`,
   `_next`/`_prev`, `_up`/`_down`). Suggest a matched pair: same modifiers on two
   neighboring keys, or the same key with and without one extra modifier. Binding one of a
   pair offers to bind the other too.
5. **Layers.** A "layer" is one modifier set (for example `rctrl+`, `lalt+lshift+`). Prefer
   layers the player already uses, because stacking on a familiar layer is easier to
   remember. Show which layer a suggestion uses.
6. **Activation mode.** Default to the action's own activation mode from the profile. Never
   suggest one the game doesn't allow for that action.

**A5. In the Commands page.** When the selected action is Unbound (or Needs Key):
- The `CommandEditor` dock shows a small card at the top: "No keyboard bind yet. Void
  Command can suggest one that's free." with a **Suggest a Keybind** button. This is a
  secondary action, since the panel's primary stays what it is now.
- The button opens a dialog following DESIGN.md §6: title, subtitle, a *Hands* / *Voice &
  Macro Pad* segment, the suggestions as chips with reasons, **Choose Another Key** (which
  uses the existing capture flow and checks conflicts live), and the activation mode
  if there's more than one allowed. Primary: **Add Keybind**. While the game is running,
  the dialog says it'll be added when Star Citizen closes.
- Once added, the action's status updates as soon as the watcher sees the file change (or
  shows "Waiting for Star Citizen to close" while it's queued).

**A6. Many at once.** A **Bind Unbound Actions** action at the top of the action list when
the filter is Unbound: pick actions (default: the ones that already have commands), choose
a purpose, review the generated set (each row editable), Apply. Uses the Builder pattern's
review page (section 3.1).

**A7. Finding out it exists.**
- Update the tour's "Your Actions" stop. Today it says Unbound actions "start working once
  they have a keyboard bind in the game". Add that Void Command can suggest one.
- The first time a player selects an Unbound action that has commands, show a one-time tip
  in the editor (Phrase Coach style, ✕ to dismiss).
- After the import shows N Unbound actions that have commands, a status-bar message
  offers to bind them (once per session at most).

**A8. Jakob's layers.** 🛑 Ask Jakob for his `actionmaps.xml` (it's at
`<install>\StarCitizen\LIVE\USER\Client\0\Profiles\default\actionmaps.xml`). Analyze his
modifier layers and F-key use, and write up what's reusable (for example, "Right Ctrl layer
for ship systems", "F keys only with Alt"). Propose any of it as defaults or as an optional
built-in "Layer Template". Don't ship his personal binds as anyone's default without his
say.

### 5.3 Done when

- An Unbound action with commands can get a working keybind without leaving Void Command,
  and the voice command works afterwards.
- No suggestion ever collides with an existing bind (in strict mode), a reserved key, a
  Void Command hotkey, or an AltGr combo on an AltGr layout. Property tests over the sample
  profile and Jakob's file.
- Every write is backed up, can be undone, and is checked after writing.
- README, ARCHITECTURE.md, guide, and privacy policy match the new behavior (approved
  wording).

---

## 6. Epic B: Keybind Builder

### 6.1 What Jakob asked for (condensed)

A guided flow that helps players build keybinds from scratch, or improve them. Nothing else
like it exists for Star Citizen, as far as Jakob knows. It should:

- Start by asking what the binds are for: keyboard, keyboard and mouse, joystick, HOTAS, and
  the other setups (HOSAS, HOSAM, HOTAM, and so on).
- For keyboard, show the default bind first.
- Split the game into sensible groups (ship flight, ship combat, ground vehicles, on foot,
  and so on), since a player might fly on sticks but fight on foot with keyboard and mouse.
- Do the most important things first, mainly movement.
- Ask whether something should be a toggle, dedicated on/off buttons, or both.
- For sticks, ask how each axis should work, then have the player move the stick the way
  they mean ("push as if you want the nose to go down") and bind from that.
- Support hats.
- Ask whether this is a primary set or a backup set (for example, binds for voice commands
  or the Stream Deck).
- Handle bulk sets like emotes: give each one a free combo, then send them to the Macro Pad.
- Import keybinds into their proper place.
- Later, perhaps learn from community layouts (Joystick Gremlin configs, popular stick
  profiles like VKB Gladiator) what most people do and suggest that.

It'll take iteration. Ship it in slices, each one useful by itself.

### 6.2 Concepts and words

Settle these in Phase 0 / B0 so the UI is consistent (add them to WRITING.md §4).

- **Setup** (the hardware): Keyboard & Mouse, HOTAS (stick + throttle), HOSAS (two
  sticks), HOSAM (stick + mouse), HOTAM (throttle + mouse), Gamepad, plus extras such as
  pedals. In the app, show the short name with a plain explanation, since many players
  don't know the acronyms.
- **Situation** (where you are in the game): Ship Flight, Ship Combat, Ship Systems (power,
  shields, scanning), Mining & Salvage, Ground Vehicles, Turrets, On Foot, EVA, Social &
  Emotes, mobiGlas & Menus. Map each to the game's action maps in data
  (`binds/situations.json`), checked against the current `defaultProfile.xml` by a tool.
- **Purpose:** *Hands* (your main way of playing) or *Voice & Macro Pad* (binds only voice
  and the Macro Pad press). This is how Jakob's "primary vs backup set" maps onto the
  game's model. Confirm with him (Q6).
- **Absolute vs relative axes**, explained in the UI with an example rather than the terms:
  - *Absolute:* where the lever sits is the value. Throttle lever at 70% means 70% speed and
    it stays there. Right for throttles without a spring.
  - *Relative:* pushing changes the value and letting go holds it, like holding W on a
    keyboard. Right for a spring-centered stick used as a throttle.
  - Verify which game actions are which by name in `defaultProfile.xml` and record them
    in `situations.json`.
- **Layers:** a modifier set, as in Epic A. Note that **Star Citizen only accepts keyboard
  modifiers**; a joystick button can't act as a modifier in the game itself. Stick players
  get layers from their stick's own software (VKB, Virpil, and others have shift modes) or
  from Joystick Gremlin with vJoy and HidHide (section 6.6A, which covers explaining and
  setting that up). Also offer the game's own alternatives (double tap, hold) where they fit.

### 6.3 The flow

Built on the Builder pattern (section 3.1). One question per page.

1. **What are you building?** Choice cards: *Start fresh from the game's defaults*, *Improve
   my current keybinds*, *Add a set for voice and the Macro Pad*, *Import a layout file*.
2. **Your setup.** Choice cards for Setup. Below them, the devices Void Command can see
   (SDL2 plus the `<options type="joystick" Product=…>` lines in `actionmaps.xml`), named
   ("VKB-Sim Gladiator NXT R"). Known models get a picture-free button map from
   `binds/devices/*.json` (section 6.5). Ask which device is left and which is right for
   HOSAS.
3. **Where you'll use it.** Situation chips, each with a device picker ("Ship Flight → HOSAS",
   "On Foot → Keyboard & Mouse"). Situations with no device are skipped.
4. **Essentials first.** For each situation, a short curated list of what matters most
   (`binds/essentials.json`, ordered). For Ship Flight on sticks, roughly: pitch, yaw, roll,
   strafe forward/back, strafe left/right, strafe up/down, throttle, boost, space brake,
   landing gear, quantum travel, decoupled mode, cruise control. For keyboard and mouse,
   the same but with the default key shown first (Jakob asked for this). Each essential is
   one compact step; the player can **Keep Default**, **Use Suggested**, or **Press Your
   Own**.
5. **Axes (sticks only).** For each axis action: "How should *Pitch* work?" (axis, or
   buttons/hat). Then "Push the stick as if you want the nose to go **down**." Listen to
   every axis on every device through SDL2. The axis with the biggest movement wins; its
   direction sets invert. Show a live meter while listening, and confirm: "Right stick,
   forward. Nose down." Retry, or pick from a list. Throttle-type axes also ask absolute or
   relative (6.2). Dead zones and curves are a later slice.
6. **Buttons and hats.** "Press the button for *Landing Gear*." Uses `triggers/capture.py`
   plus SDL2 joystick capture. Hats: offer hats as groups (a hat for target cycling: up next,
   down previous). Conflicts show inline with the action that already has it, and **Swap**
   or **Pick Another** buttons.
7. **Toggle, dedicated, or both.** Where the game offers both a toggle and separate on/off
   actions (detected by name and `is_toggle`; for example a toggle plus deploy/retract
   pairs), ask once per pair: "One button that switches it", "Separate on and off
   buttons", or "Both". "Both" binds the toggle for hands and the dedicated pair on the
   Voice & Macro Pad layer, which is exactly what voice wants ("gear down" should never
   raise the gear).
8. **Everything else in this situation.** After the essentials, offer: *Suggest the rest*
   (Epic A's engine fills every remaining action on the chosen purpose), *Go through them
   one by one*, or *Leave them*.
9. **Review.** All changes grouped by situation, editable, conflict-checked. Apply (Bind
   Writer), Save as Layout File, or Back.
10. **After.** Offer to add voice commands for the new binds (prefilled with the in-game
    names, using the existing phrase suggestions) and to put them on the Macro Pad.

**Bulk sets** (emotes and similar): a shortcut from page 1, *Bind a whole group*. Pick the
group (Social & Emotes), pick a layer the player never presses by hand, review, apply. Then
offer **Add to Macro Pad** (one button per emote, using `streamdeck/keyart.py`) and **Add
Voice Commands** ("wave", "salute").

**Import a layout file:** pick a `layout_*_exported.xml`, show what it would change by
situation, tick which situations to take, review, apply. Device instance numbers (js1, js2)
can differ between machines; ask the player to match the file's devices to theirs when the
product names don't line up.

### 6.4 Slices (each one ships alone)

| Slice | Scope | Value |
|---|---|---|
| B0 | Builder shell, words, `situations.json` and `essentials.json` with checker tools | Foundation |
| B1 | Keyboard & Mouse: essentials with defaults shown, toggle/dedicated, Suggest the rest, review, apply | Useful to every player |
| B2 | Bulk sets: emotes → layer → Macro Pad → voice commands | Showcase, low risk |
| B3 | Sticks: device detection, button and hat capture, conflicts | HOTAS/HOSAS players |
| B4 | Sticks: axis capture by intent (nose-down test), invert, absolute/relative | The signature moment |
| B5 | Import layout file with per-situation merge | Setup migration |
| B6 | Known device maps (VKB Gladiator NXT EVO L/R, Virpil Constellation Alpha, Thrustmaster T16000M, TWCS) with button names | Polish |
| B7 | Research spike: community patterns (6.6) | Smarter suggestions |
| B8–B9 | Button-doubling explainer and Stick Setup Guide (6.6A) | Doubles what a stick can do |
| B10–B11 | Gremlin starter files and the Setup Check (6.6A) | Removes the hardest part |

🛑 Gate before B4: show Jakob the real before/after `actionmaps.xml` fixtures for axes,
invert, and curves (section 3.2, "learn the format"), and the plan to write them.

### 6.5 Device maps

`binds/devices/<vendor>-<model>.json`: the product name patterns it matches, axes with
friendly names ("Stick X"), buttons with friendly names and positions ("Trigger, stage 1",
"Hat 1 up"), and which side it's normally held on. The builder works without one (generic
"Button 12"); a map just makes it friendlier. Make the format easy for players to contribute
by pull request, and add a test that validates every map file.

### 6.6 Research spike: what players commonly do (B7)

Optional and time-boxed. Gather publicly shared Star Citizen layouts for common sticks,
**recording each source and its license**. Only aggregated statistics get stored or shipped
(for example, "62% of Gladiator NXT HOSAS layouts put Landing Gear on a hat"), never
someone's layout file. Output: a report for Jakob and, if it's worth it, a `popular.json`
that adds a "Popular choice" hint to suggestions. 🛑 Jakob decides whether to ship it.

### 6.6A Going further with sticks: Joystick Gremlin, vJoy, and HidHide

Star Citizen can't use a stick button as a modifier, so a stick has only as many binds as it
has buttons. Experienced stick players get around that with three free Windows tools, and
Jakob runs this setup himself (two Gladiators and pedals through Joystick Gremlin into two
vJoy devices, with HidHide hiding the real hardware, and a held Modifier button that gives
every button a second job). The builder should tell stick players this exists, explain it
in plain words, and walk them through it. Today most players only learn it from long guides
and videos.

**What each tool does, in the words the app should get across** (draft meaning, not final
copy; see 0A):

- **Joystick Gremlin** reads your real sticks and can change what each button does. The big
  one: hold one button, and every other button does something else while you hold it. That
  doubles your buttons.
- **vJoy** makes virtual sticks. Gremlin sends everything to them, and Star Citizen binds to
  those instead of your real sticks.
- **HidHide** hides your real sticks from Star Citizen, so the game sees only the virtual
  ones and never gets the same press twice.

Links (verify they're current when building; link to the official sources, never rehost the
installers):

- Joystick Gremlin: `https://whitemagic.github.io/JoystickGremlin/` (current major version
  is R14; releases on GitHub `WhiteMagic/JoystickGremlin`)
- vJoy: the signed driver from Brunner Innovation's fork on GitHub
  (`BrunnerInnovation/vJoy`), not the old SourceForge builds
- HidHide: `https://github.com/nefarius/HidHide`

**Stories:**

- **B8. Tell them, at the right moment.** In the builder, after the player picks a stick
  setup, a short card explains the button-doubling idea in two or three sentences, with
  **Show Me How** and **Not Now**. Also in the guide, and from Diagnostics when Void Command
  sees a stick setup. Never shown to keyboard-only players. Windows only; on Linux say
  these tools are Windows-only.
- **B9. Stick Setup Guide.** A step-by-step guide inside the app (Builder pattern, 3.1),
  one step per page, each with what to do, how to tell it worked, and the most common
  mistake at that step. The order matters and the guide enforces it:
  1. Install vJoy, then open Configure vJoy and turn on two devices with enough buttons and
     every axis.
  2. Install Joystick Gremlin and load the starter profile (B10).
  3. Install HidHide, then reboot. In HidHide, add Joystick Gremlin to the allowed apps,
     **never Star Citizen**, then hide the real sticks and pedals. The vJoy devices stay
     visible. Unplug and replug the sticks (or reboot), since HidHide only hides a device
     when Windows next finds it.
  4. Start Gremlin with the profile on, then start Star Citizen. The game only checks
     devices when it launches.
  5. If the two sticks come up swapped in game, the `pp_resortdevices` console command
     fixes the order (give the exact command for their setup).
  6. Bind in game, or continue in the Keybind Builder.
  Check every community claim above against current versions while building; tools and the
  game change.
- **B10. Starter files.** Ship templates in `assets/gremlin/`:
  - A starter Joystick Gremlin profile with a **Base** mode and a **Modifier** mode held
    on one button, using one simple numbering rule: a button sends its own number normally,
    and its number plus 30 while Modifier is held (button 11 becomes 41). Jakob uses that
    rule today and it keeps binds easy to read in game.
  - Versions for one stick, HOTAS, and HOSAS (two vJoy devices), with pedals optional.
  - A matching Star Citizen layout file that clears the game's own stick defaults, so old
    binds don't fight the new ones.
  - Gremlin profiles name devices by their hardware id, which differs on every PC. The
    template uses placeholders the player assigns in Gremlin; a later slice can **fill the
    template for their exact devices** using the ids SDL2 and Windows report. 🛑 Ask Jakob
    for the Gremlin profile he built so the template follows its structure, and confirm
    the format against Gremlin R14 (the R13 and R14 formats differ). Read the format from
    Gremlin's source, not from memory.
- **B11. Setup Check.** A Diagnostics check that looks at what Star Citizen will see and says
  what's wrong in plain words: real sticks and vJoy both visible (double presses), vJoy
  installed but no Gremlin running, vJoy devices with no axes turned on, Gremlin running
  without a profile active. Uses SDL2 device lists and the `<options>` lines in
  `actionmaps.xml`, and only reads.
- **The builder understands it.** When the game sees vJoy devices, the builder captures
  presses through vJoy (what Star Citizen sees) and labels them with Gremlin's layer where it
  can ("Button 11, or 41 with Modifier held").

### 6.7 Done when (per slice)

- Every slice's flow completes end to end on the sample profile and on Jakob's real
  profile (copy, never his live file, in tests).
- Applying writes exactly what the review showed (reparse check), with backup and undo.
- Every page passes the DESIGN.md §10 sweep, and works by keyboard alone.
- Guide gains a Keybind Builder section; tour gains a stop or a mention (Jakob's call).

---

## 7. Epic D: Contract Board

### 7.1 What Jakob asked for

Haulers take many contracts at once and can't see them together in game. Void Command should
capture each contract when it's accepted, pull out what matters (what, how much, from where,
to where), and show it in an overlay that stays readable during the run. The information
should be laid out by what the player needs to do: if everything goes to one place, show
where to pick things up; if it's a mix, show clearly what goes where, for example
"Brookfield: pick up X SCU Waste. Milwaukee: pick up X SCU Potassium. Waukesha: drop off
both." The player should be able to rearrange items and cross them off, in an overlay they
open with a hotkey. Shared contracts need an on-demand way to read the contract's details
page with a keybind, because accept-time capture can't see them.

### 7.2 Where the data comes from (in order of trust)

Research for this spec turned up a better primary source than screen reading alone:
**Star Citizen writes contract events to `Game.log`.** Observed by community tools on 4.10:

| Event | Log evidence (verify against current LIVE; patterns go in `patterns.json`) |
|---|---|
| Contract accepted | `<SHUDEvent_OnNotification>` with `Added notification "Contract Accepted: <title>: " … MissionId: […]` |
| Contract shared | `Contract Shared: <title>` notification (reportedly with an all-zero mission id), then `Contract Accepted` with the real id a few seconds later; another tool reports `Received share push message: ownerId[…] - missionId[…]` |
| New objective | `New Objective: <text>` notifications, for example deliver lines with SCU |
| Contract complete / ended | `Contract Complete: <title>`; `<EndMission>` with `CompletionType[Complete|Abandon|…]`; `<MissionEnded>` |
| Login re-announce | The game logs `Contract Accepted` again for every contract still held at login, so dedupe by MissionId and keep the earliest |

Known gaps (from the same sources): objectives are only logged when the contract is
**tracked** at accept time; an untracked contract logs only its first objective. **Pickup
locations aren't in the log at all.** A shared contract gives the receiver no objective
lines.

So the board uses four sources, each one marking how sure it is:

1. **Game.log** (section 3.4): knows *that* a contract exists, its id and title, when it
   ended, and some objectives. Always on when the board is on. Works on Linux too.
2. **Read on Accept (OCR):** when a `Contract Accepted` line arrives and the game is in
   front, grab the game window a few times between about 1 and 3 seconds later (the details
   panel's objective lines appear over about a second and a half), read the contract
   details region, merge the reads, and keep only what agrees with the log. Uses the
   existing OCR engine (`ocr/engine.py`) and capture.
3. **Read Contract hotkey (and voice phrase):** reads whatever contract details page is on
   screen right now. Needed for shared contracts, untracked ones, and anything the
   accept-time read missed. Jakob's "coach the player to accept in one spot" idea isn't
   needed this way: the log says when to look, and the hotkey covers the rest.
4. **By hand:** any field can be typed or picked from a list; a hand-set value counts as
   certain.

**Future source:** Star Citizen has started exposing a local telemetry stream (gRPC on
`127.0.0.1`, off unless the player enables it) with a tracked-contract group in PTU builds:
title, objectives completed and total, current objective text. When it reaches LIVE, it's
an easy fourth reader. Leave a seam for it (`contracts/sources/`), don't build it now.

### 7.3 Reading the contract page (OCR details)

- **Text comes from the game's own words.** Objective lines are built from templates in
  `global.ini` (which the importer already reads). Find the hauling objective templates
  ("Deliver %… SCU of %… to %…", "Pick up … at …" and so on; search the file) and turn
  them into match patterns at import time, so wording changes in a patch are picked up
  without code changes, and other languages work where the game uses them.
- **Places and cargo are matched against known names**, not trusted as read. Build the
  location list and commodity list from `global.ini` labels and fuzzy-match (RapidFuzz,
  already a dependency) each read. Below the threshold, mark it unsure and ask.
- **Where to look:** start with the whole game window and `find` the details panel by its
  heading text, then lock onto that region, like the mining reader does with
  `SEARCH_AREA`. Record it per resolution in `config` so later reads are fast.
- **Merge reads:** a line counts when at least 2 of the burst's reads agree on it.
- **Cost:** one burst is about 5 full reads (roughly 0.5–1 s of CPU each at 3440 × 1440 per
  `OCR.md`). Run the burst at below-normal priority, and only on Accept or the hotkey.
  Never poll.
- Linux: OCR isn't available there, so the board uses the log and manual entry, with a
  `warnText` (DESIGN.md §8).

### 7.4 Data model

`dudecmd/contracts/model.py`:

```text
Contract
  id            MissionId from the log, or a local id for hand-made ones
  title, giver, kind (AToB, MultiToSingle, SingleToMulti, other)
  accepted_at, ended_at, status (active | complete | failed | abandoned)
  shared        bool
  legs          list[Leg]
  sources       which of log / accept-read / hotkey-read / hand filled what

Leg
  id            "<contract id>:<n>"
  cargo         commodity name (matched to the game's list)
  scu           int, and scu_done (from objective "0/12" counts where the log or page shows it)
  pickup        place or None
  dropoff       place or None
  sure          "sure" | "guess" | "unknown" per field
  done          bool (player crossed it off, or the game said so)
  order         int (player's own order)
```

Saved in `<app data>/contracts.json`. Survives app restarts and game relaunches. Ended
contracts move to a short history (last 20) and leave the board.

### 7.5 The board: views

Default view, **By Stop**, answers "what do I do where?":

```text
Brookfield            Pick up   12 SCU Waste            (Contract: Covalex A)
Milwaukee             Pick up    8 SCU Potassium        (Contract: Covalex B)
Waukesha              Drop off  12 SCU Waste · 8 SCU Potassium
```

Other views, switched by a segment: **By Contract** (each contract with its legs) and **By
Cargo** (each commodity, total SCU, where from and to). Collapse a contract that goes all to
one place into one line ("4 pickups → Waukesha").

Each stop also shows a **box breakdown** for the SCU, split into the largest allowed box
sizes (for example 20 SCU → 2 × 8 + 1 × 4), if the player turns it on and sets their ship's
largest box size. Jakob already uses an 8/4/2/1 breakdown for Pyro runs; that's the default.
Contract cargo caps by grade (Small grade up to 4 SCU boxes, larger grades up to 8 or 16)
should come from the read where it shows.

**Uncertain fields** are visible: a guess shows in `muted` with a `~`; unknown shows "?"
as a `#rowLink` to fill in. Nothing uncertain looks certain.

### 7.6 The overlays

Two parts, both registered with the Overlay System (3.5) and following section 3.3:

- **Contract strip** (passive, click-through): a compact strip showing the next stop and
  what to do there, or "3 contracts · 5 stops". Optional; off by default; arranged like the
  other overlays.
- **Contract Board** (interactive): opened and closed with the **Contract Board** hotkey or
  a phrase ("show contracts", "hide contracts"). Shows the full board with the views above.
  The player can cross off a leg (click), reorder stops (drag by the grip), hide a contract,
  fix a field (click a `~` or `?`), and remove a contract (with confirmation, since it's
  still active in game). Goes passive on Esc, the hotkey, or 20 s idle.

Both are masked from OCR. Both only show over the game in Borderless or Windowed mode (same
note as the existing overlays).

### 7.7 Hotkeys and voice

- Settings › Hotkeys gains **Read Contract** and **Contract Board**, built like the
  existing Abort and Mute hotkey lists (`config["abort_hotkeys"]` pattern).
- Built-in phrases, like `abort_phrases`: "read contract", "show contracts", "hide
  contracts", "next stop". Editable in settings. These are app actions, not game keybinds,
  so they never press anything in the game.
- The overlay's result line confirms a read: "Read: Covalex, 3 cargo lines" or "Couldn't
  read the contract. Open its details in your mobiGlas and try again."

### 7.8 Stories

- **D1.** Game.log reader (section 3.4) with contract events, dedupe, shares, ends.
  Fixtures from real logs (🛑 ask Jakob for a few `Game.log` files from hauling sessions,
  including a shared contract and an untracked one).
- **D2.** Contract store and model, with merge rules between sources and sureness per field.
- **D3.** `global.ini` objective templates → patterns; location and commodity lists.
- **D4.** Read on Accept (burst, region lock, merge, agreement with the log). Off unless OCR
  is on; offer to turn OCR on from the Contract Board settings group, like the tour's
  Turn On.
- **D5.** Read Contract hotkey and phrase.
- **D6.** Board views and box breakdown, in the main window first (a **Contracts** panel or
  tab, 🛑 Jakob picks where it goes), so it's testable before the overlay exists.
- **D7.** Interactive overlay and passive strip.
- **D8.** Settings group (Settings › Contracts or under Screen Reading; follow the audit's
  conclusion), guide section, tour mention, CHANGELOG.
- **D9 (later).** Route order suggestion; telemetry stream source.

### 7.9 Prior art and licensing

`github.com/alexisdematos/SC-hauling` does something close to this (log-triggered OCR
burst, objective parsing, contract kinds). **It's GPL-3.0. Void Command is MIT. Don't copy
or adapt its code.** Its README is a useful description of game behavior (which lines exist,
what's missing, how shared and untracked contracts behave); verify every claim against your
own fixtures. It also turns on automatic `/showlocation` keystrokes; Void Command doesn't
send keystrokes the player didn't ask for, so don't.

### 7.10 Done when

- Accepting 3 tracked hauling contracts in game fills the board correctly with no typing.
- A shared contract gets filled by one Read Contract press on its details page.
- Uncertain fields are always marked, and fixable in one or two clicks.
- The board survives an app restart and a game relaunch without duplicates.
- With OCR off, the board still works from the log and by hand, and says what it's missing.
- No CPU work while idle; OCR runs only on Accept and on the hotkey.

---

## 7A. Epic E: Notepad

### 7A.1 What Jakob asked for

Notes the player can pin over the game: free-form text with light formatting (check boxes,
bullets, numbered lists, text sizes, bold, italics, headings), the system's own emoji, and a
few fonts that come with the operating system. Each note can be resized and placed anywhere.
Notes have to work alongside every other overlay at the same time. While the note is being
edited, it has a **pin** button: pinned, the note stays on screen while playing after the
editor closes; unpinned, it hides when the editor closes.

### 7A.2 How a note works

Built on the Overlay System (3.5) and the interactive overlay rules (3.3).

- **Two states, like the Contract Board.** *Editing* (interactive: takes the mouse and
  keyboard, shows a small toolbar) and *closed* (click-through, never takes focus). The
  Overlay Focus key or phrase opens editing on all notes; each note can also have its own
  hotkey. Esc, the key again, or 20 s of no mouse or typing closes editing.
- **The pin.** A pin button in the note's toolbar, shown only while editing. It decides
  what happens when editing closes:
  - **Pinned:** the note stays on screen, click-through, while the player games.
  - **Unpinned:** the note hides. It comes back the next time editing opens.
  Pin state is saved per note and per layout (O5). The pin shows its state by shape (a
  filled pin and a hollow pin) and by its tooltip, never by color alone.
- **Many notes.** Players can have several notes (a checklist, a route, a shopping list).
  A **New Note** action in Settings › Overlays › Notes and in the tray menu; each note has a
  name, shown in Arrange All and in the notes list. Deleting a note asks first.
- **Placement and size.** Drag by the toolbar to move, edges and corners to resize, the same
  handles as arrange mode. Size limits keep the toolbar usable (a minimum width) and keep a
  note on screen.
- **Look.** Per note: background (from a short list of presets that all pass contrast with
  their text color, plus a custom color), background opacity (text stays fully opaque),
  and font. Uses the same look controls as the other overlays where they overlap.

### 7A.3 Formatting

Use Qt's own rich text (`QTextEdit` / `QTextDocument`), which already supports everything
asked for: bold, italic, headings, bullet and numbered lists, and check boxes (Qt's list
markers for checked and unchecked items).

- **Toolbar** (while editing): Heading, Bold, Italic, Bullets, Numbers, Check Box, text size
  (a small set of steps, not a free number), font, emoji. Icons from the app's icon set
  (DESIGN.md §9), with tooltips that name the shortcut.
- **Shortcuts:** Ctrl+B, Ctrl+I, Ctrl+Shift+7 / 8 / 9 for numbers / bullets / check boxes,
  Ctrl+1 / 2 / 0 for heading 1 / heading 2 / body text. Typing `- `, `1. `, or `[ ] ` at the
  start of a line starts that list, the way most note apps work.
- **Check boxes** toggle with a click while editing, and with Ctrl+Enter on the current
  line. Checked items show a tick and, optionally, strike-through, so done items read
  differently without relying on color.
- **Emoji:** the operating system's emoji, through its own emoji picker. On Windows, Win+.
  opens the picker and inserts into the focused note; confirm this works with Void
  Command's overlay window style, and fix focus handling if it doesn't. The toolbar's emoji
  button opens that same picker (send Win+. to the note's own window, which is a key press
  the player asked for). Render with the system's color emoji font (Segoe UI Emoji on
  Windows). On Linux, the button opens the desktop's picker where one exists and says
  so with a `warnText` where it doesn't.
- **Fonts:** Void Command's own two (Lato, Saira Semi Condensed), plus a short list of fonts
  that ship with the operating system, checked at run time and listed only if installed.
  Windows: Segoe UI, Consolas, Georgia, Cascadia Mono where present. Linux: whatever
  fontconfig offers for sans, serif, and mono. Never bundle new fonts for this.
- **Paste** keeps the supported formatting and drops the rest (colors, tables, images).

### 7A.4 Saving

- Each note saves as it changes (debounced, 1 s) to `<app data>/notes/<id>.json`: name,
  pin, geometry, look, and the text. Store the text as Qt's HTML for formatting fidelity,
  and keep a Markdown copy beside it (`QTextDocument.toMarkdown`) so notes can be read
  outside Void Command and exported.
- **Export** a note as Markdown or plain text, and **Import** a Markdown file as a new note.
- Notes are never sent anywhere. Share them by exporting.

### 7A.5 Typing while the game is running

- While a note is being edited, it has keyboard focus, so Star Citizen isn't the active
  window. Voice commands already only press keys while the game is in front, so nothing
  types into the game by accident. Confirm this with a test.
- **Push-to-talk keys still work as push-to-talk** while editing, but their key must not
  type into the note (for example a Caps Lock push-to-talk mustn't flip caps in the text).
  Check how the input hooks behave with a focused overlay and fix it in `dudecmd/system/`.
- When editing closes, focus goes back to the game window (3.3).

### 7A.6 Voice

- Phrases (editable, like `abort_phrases`): "show notes", "hide notes", "edit notes".
- **Later slice (E5): dictate into a note.** "Note: pick up medpens at Lorville" adds a line
  to the chosen note using the recognizer that's already running. Only after E1–E4 ship.

### 7A.7 Accessibility

- Text scales with Settings › Accessibility › Text size, on top of the note's own size.
- High Contrast overrides note backgrounds with the High Contrast palette while it's on.
- Check boxes, the pin, and the active toolbar buttons show state by shape and tick, never
  by color alone, so Color Vision settings aren't even needed for them.
- A custom background that fails 4.5:1 with its text shows a `warnText` in the note's look
  settings and offers the nearest color that passes.
- Every toolbar control has an accessible name and keyboard access; Tab moves from the text
  to the toolbar and back.
- Reduce Motion: notes open and close without fading.

### 7A.8 Stories

| Story | Scope |
|---|---|
| E1 | Note overlay: editing and closed states, pin, move and resize, saving |
| E2 | Formatting toolbar, shortcuts, list typing, check boxes, paste rules |
| E3 | Fonts, emoji (Windows first), look settings with contrast checks |
| E4 | Several notes, Settings › Overlays › Notes, tray menu, phrases, export and import |
| E5 | Dictation into notes (later) |

### 7A.9 Done when

- A pinned note stays readable over the game while playing and never takes a click or a key
  from it; an unpinned note hides when editing closes.
- Notes, the three existing overlays, and the Contract Board can all be on screen at once,
  arranged together in Arrange All, and focused together with one key.
- Every formatting feature asked for works by mouse and by keyboard.
- Notes survive restarts and keep their place on screen.
- No redraws while closed and idle.

---

## 7B. Epic F: Price Check (UEX)

### 7B.1 What Jakob asked for

An overlay where the player looks up prices from UEX (uexcorp.space): what a commodity or
item costs or sells for, and where, plus the going rate for player-to-player trades on the UEX
marketplace. It should cover everything UEX tracks, and the lookup should be a fast,
predictable search, not a web page.

### 7B.2 Decision: native lookup, no browser overlay

Jakob leans against a browser overlay, and the research agrees:

- A browser overlay means bundling Qt WebEngine (Chromium), which would add a very large
  download and a lot of memory to an app that's built to stay light next to the game.
- A website can't follow the app's design rules, High Contrast, text size, or the overlay
  system, and it can't be driven by voice.
- UEX has a documented API with everything needed, so Void Command can show exactly the
  numbers a player wants in its own overlay.

Every result can still offer **Open on UEX**, which opens that item's page in the player's
normal browser.

### 7B.3 What UEX's API offers (checked December 2026; re-check when building)

Base URL `https://api.uexcorp.uk/2.0/{resource}`, JSON. The overview page lists Bearer-token
authentication, and each public price endpoint's page lists no authorization. Confirm which
endpoints need a token before building.

| Need | Endpoint | Notes from the docs |
|---|---|---|
| Item catalog | `items` (needs `id_category`), `categories` | No free-text search parameter, so search has to be local. Updated each patch, cached a day. |
| Commodity catalog | `commodities` | |
| Shop prices for items | `items_prices` (by item or up to 10 terminals), `items_prices_all` | Last, min, max, and average buy/sell, weekly and monthly; terminal and location names. Updated daily. |
| Commodity prices | `commodities_prices`, `commodities_prices_all` | Per SCU, per terminal, with stock and container sizes. `_all` is the whole set in one call, updated hourly. |
| Raw ore prices | `commodities_raw_prices(_all)` | |
| Player trade rates | `marketplace_prices_averages(_all)` | Average asking price per item, quality tier, buy/sell, and currency, with 7-day and 30-day averages and how many listings make it up. Hourly. Accepts `item_name` and `item_uuid`. Replaces the deprecated `marketplace_averages`. |
| Live player listings | `marketplace_listings` | Active ads: price, buy/sell, quality, location, seller name, expiry. Realtime. |
| Places | `terminals`, `star_systems`, `planets`, `space_stations`, `cities`, `outposts` | For "where" and for filtering by system. |

Limits: the docs give a daily quota and a per-minute cap, and two of their own pages disagree
on the numbers (60 versus 120 a minute). Design for the lower one. UEX describes its data as
community-reported and its API as a work in progress that can change.

### 7B.4 How it works

- **Nothing is fetched until the player uses it.** Jakob's rule: Void Command never pulls
  UEX data in the background or on a timer. It calls UEX only when the player opens Price
  Check or asks for a price, and then only for what that lookup needs.
  - **Catalog** (categories, items, commodities, terminals, places): fetched the first time
    the player opens Price Check, kept in a small SQLite database in app data, and refreshed
    on first use after a game patch or after 7 days. The item list needs one call per
    category, so spread those calls out and fetch only the categories the player's search
    needs first.
  - **Prices:** fetched for the one item or commodity looked up (`items_prices?id_item=`,
    `commodities_prices` for that commodity, `marketplace_prices_averages?id_item=`), and
    cached for as long as the docs say that data stays current (1 hour for trade averages
    and commodity prices, 1 day for item shop prices). A second lookup inside that window
    costs no call.
  - **No bulk dumps** (`*_all` endpoints) unless UEX says they'd rather have one large call
    than many small ones. Ask them (7B.7).
  - Count every call; Diagnostics shows calls today and this hour.
- **Search is local and deterministic.** Typing searches the local catalog (RapidFuzz,
  the same normalizing the command matcher uses), so results appear as you type with no
  network wait, and the same words always give the same answer. Match names, slugs, codes
  (commodity codes like "QUAN"), and a small alias list in data (`market/aliases.json`:
  "quant" → Quantainium, "laranite" spelled several ways). Close calls show both options
  rather than guessing.
- **Live calls only for what changes by the minute.** Opening an item's **Player Market**
  view fetches its `marketplace_listings` right then, for that one item.
- **Offline:** search and the last fetched prices still work, with their age shown. No crash,
  no blank overlay.
- **Every price shows its age** ("Updated 40 min ago") and its source. Old data
  (older than its expected update interval × 3) shows a `warnText`.

### 7B.5 What a result shows

Draft content (wording per 0A; layout per DESIGN.md):

- **Commodity:** best places to sell and to buy, sorted by price per SCU, each with the
  terminal, the price, stock or demand in SCU, and data age. Filter by star system,
  defaulting to the system the player is in when Game.log says so (Epic D's log reader).
  Raw ores note quality where UEX has it.
- **Item:** shops that sell it, cheapest first, with location; shops that buy it, if any.
- **Player Market:** going rate by quality tier for buying and selling (current average,
  7-day, 30-day, and how many listings it comes from, so a rate built on one listing looks
  like it), then current listings with price, quality, location, seller, and when they
  expire, each with Open on UEX. A rate from fewer than 3 listings is marked as thin.
- **Vehicles** (later slice): purchase and rental prices from the `vehicles_*` endpoints.

### 7B.6 The overlay

A **Price Check** overlay, interactive per section 3.3, part of the Overlay System (3.5):

- Opened by its own hotkey, Overlay Focus, or a phrase. Opens with the search box focused;
  Esc closes it and returns focus to the game.
- **Voice:** "price check quantainium", "price of laranite", "going rate for P8-SC" open
  the overlay on that result. The phrase's item name goes through the same local search.
  This is the feature's strongest form: one breath, no typing, mid-flight.
- Recent and pinned lookups listed under the search box when it's empty.
- A compact result can be pinned (like a note) to keep one price on screen while trading.

### 7B.7 Being a good UEX citizen

- **Jakob emails UEX in parallel; build as if they've agreed.** Adjust if their answer
  changes anything. Ask them: whether a free open-source app may use
  the API this way (the site's terms limit *website* use to personal, non-commercial use and
  don't say much about the API); whether each player needs their own token or the app can
  register one (a token in a public repo isn't secret); preferred attribution; and whether
  they'd want price reports sent back from Void Command later (UEX accepts submissions;
  out of scope now, and only ever with the player's say-so).
- If each player needs a token: a field in Settings with a link to UEX's My Apps page, and
  the feature explains what to do in one sentence when it's missing.
- Attribution on every result ("Prices from UEX", linked) and in the guide and About, using
  UEX's "Powered" badge if they want it.
- Send a `User-Agent` and `X-Client-Version` with Void Command's version, so UEX can see
  the traffic and the app's version.
- Back off on `requests_limit_reached` and on errors (exponential, capped); never retry in a
  tight loop.
- Privacy guide section: what's sent to UEX (searches made live, like listing lookups; no
  personal data) and that the feature is off until turned on.

### 7B.8 Stories

| Story | Scope |
|---|---|
| F0 | Spike: call each endpoint, record real responses as fixtures, confirm auth and limits (Jakob's email to UEX runs in parallel) |
| F1 | On-demand catalog and price cache (SQLite), with fixtures and offline behavior |
| F2 | Local search with aliases and close-call handling |
| F3 | Commodity and item results in the main window (a **Prices** tab or panel; Jakob picks) |
| F4 | Player Market view with live listings |
| F5 | Price Check overlay, hotkey, voice phrases, pinned result |
| F6 | Location-aware defaults from Game.log; vehicles slice |

### 7B.9 Done when

- Typing or saying an item name shows its prices in under 100 ms from local data.
- Every number shows where it came from and how old it is.
- With no network, search and last-known prices still work.
- No UEX call happens unless the player opened Price Check or asked for a price (tested).
- Calls stay far under UEX's limits (shown in Diagnostics).
- Attribution is in place, matching whatever UEX asks for.

---

## 8. Cross-cutting requirements

- **Settings:** every new feature gets a `SettingsGroup` with a `Switch` to turn it off,
  and search keywords. Dimmed, never hidden, when a prerequisite is off (DESIGN.md §5).
- **Guide (`assets/guide.md`):** a section per feature. Privacy wording only in the guide's
  Privacy section; update it for game-file writes, log reading, and contract screenshots
  (kept in memory, never saved unless a debug option is on).
- **What's New / CHANGELOG:** per `docs/WHATS_NEW.md`, in the house voice.
- **Accessibility:** keyboard-only paths for every flow; High Contrast; text size scaling;
  Reduce Motion; Color Vision status colors on the board.
- **Linux:** each feature states what doesn't work there with a `warnText` (OCR parts of D;
  game-running detection under Proton needs testing).
- **Performance budgets:** nothing redraws at rest; no polling OCR; log tail ≤ 1% CPU;
  the Builder's axis listener runs only while its page is open.
- **Tests:** unit tests for every pure module (suggest, occupancy, reserved, writer, parser,
  merge, breakdown, breath curve); golden-file tests for the writer; UI smoke tests in the
  existing style; design tests for new rules.
- **Telemetry:** none. Nothing leaves the PC.

---

## 9. Open questions for Jakob (with defaults so work doesn't stall)

| # | Question | Default if no answer |
|---|---|---|
| Q1 | Slow the infall swirls by 50% too, or only the breath? | Only the breath |
| Q2 | Direct edit of `actionmaps.xml` (with backups, game closed), or layout files only? | Direct edit, with Save as Layout File as an option |
| Q3 | Final wording for the README / guide promise about changing binds | Hold the release until approved |
| Q4 | Share your `actionmaps.xml` so the F-key and layer rules can learn from it? | Use game data only |
| Q5 | Name for the wizard: "Keybind Builder"? | Keybind Builder |
| Q6 | "Primary vs backup set" = *Hands* vs *Voice & Macro Pad*? | Yes |
| Q7 | Which sticks get device maps first? | VKB Gladiator NXT EVO L/R, Virpil Constellation Alpha, Thrustmaster T16000M + TWCS |
| Q8 | Community layout research (B7): worth it? | Time-box to a report; don't ship data without approval |
| Q9 | Contract Board home in the main window: new tab, or a panel? | A new **Contracts** tab |
| Q10 | Share a few `Game.log` files from hauling sessions (one with a shared contract)? | Build from documented patterns, mark the parser unverified |
| Q11 | Should Read on Accept be on by default once OCR is on? | Yes |
| Q12 | Keep overlays as separate windows managed together (3.5), with Dock left for later? | Yes |
| Q13 | Share your Joystick Gremlin profile to base the starter templates on? | Build a template from Gremlin R14's format, with the +30 Modifier rule |
| Q14 | Pinned notes: show in every layout, or only the layouts they were pinned in? | Per layout |
| Q15 | UEX's answers on API use, tokens, bulk versus small calls, and attribution (7B.7) | Build as if agreed; adjust when they reply |
| Q16 | Prices home in the main window: new tab, or a panel? | A new **Prices** tab |

---

## 10. Milestones

| Release | Contents |
|---|---|
| 0.15.0 | Phase 0 fixes, Epic C, Bind Writer (A1) behind a hidden flag |
| 0.16.0 | Epic A complete; README promise updated |
| 0.17.0 | Overlay System (O1–O6); Epic E: E1–E4 |
| 0.18.0 | Epic D: D1–D6 (log, store, reads, board in the main window) |
| 0.19.0 | Epic D: overlays (D7–D8); Epic F: F1–F5; Epic B: B0–B2 |
| 0.20.0+ | Epic B: B3–B6 and B8–B11, then B7 if approved; Epic E: E5 |

---

## Appendix A: Glossary

- **HOTAS:** Hands On Throttle And Stick (a stick in one hand, a throttle in the other).
- **HOSAS:** Hands On Stick And Stick (two sticks; common for Star Citizen because ships
  move in six directions).
- **HOSAM / HOTAM:** a stick or throttle in one hand and a mouse in the other.
- **Layer:** a set of keyboard modifiers that turns every key into another key
  (`rctrl+` layer).
- **Action map:** the game's grouping of actions (`spaceship_general`, `player`, …).
- **Unbound / Needs Key / Ready:** Void Command's statuses for an action with no bind, only
  joystick or gamepad binds, or a keyboard or mouse bind voice can press.

## Appendix B: Paths

| What | Where (LIVE; PTU and others alike) |
|---|---|
| Player binds | `StarCitizen\LIVE\USER\Client\0\Profiles\default\actionmaps.xml` |
| Layout files | `StarCitizen\LIVE\USER\Client\0\Controls\Mappings\layout_<name>_exported.xml` |
| Game log | `StarCitizen\LIVE\Game.log` (new each launch; old ones in `logbackups\`) |
| Defaults and text | `Data.p4k` → `defaultProfile.xml`, `global.ini` (already read) |

## Appendix C: Sources consulted for this spec

- RSI support: keybinding profiles, export and import (layout file naming and folder).
- Community binding guides (Subliminal's curated bindings; BuzZz Killer's bindings): the
  MFD-clearing bug when loading a profile over another; keyboard-only modifiers.
- `github.com/alexisdematos/SC-hauling` README (GPL-3.0, behavior reference only):
  Game.log contract lines, OCR timing after accept, untracked/shared gaps, contract kinds.
- `gameglass.gg/games/star-citizen/data`: Game.log notification format, telemetry stream.
- Quartermaster and SC-Tools issue trackers: Contract Accepted/Shared/Complete lines,
  re-announce on login, shared-contract behavior.
- starcitizen.tools: Contract Manager tabs, hauling grades and box sizes.
- Subliminal's curated bindings setup pages: vJoy, HidHide, and Joystick Gremlin install
  order, HidHide allow-list rules, `pp_resortdevices` for two vJoy devices.
- Joystick Gremlin docs (whitemagic.github.io), nefarius/HidHide on GitHub.
- UEX API 2.0 docs (uexcorp.space/api/documentation): endpoint list, per-endpoint pages for
  `items`, `items_prices`, `commodities_prices_all`, `marketplace_prices_averages`,
  `marketplace_listings`; UEX terms (uexcorp.space/about/terms).
