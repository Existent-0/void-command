# Proposed DESIGN.md Additions

Draft text for the new shared patterns in spec section 3, written to drop into
`docs/DESIGN.md` as sections 11 to 15 once Jakob has read the audit. Section 5 of the audit
(decision 7) asks for the go-ahead. Measurable rules list the test that will check them.

---

## 11. Multi-step flows (the Builder)

The first-run wizard and the Keybind Builder share one shell (`ui/widgets/builder.py`, built
from `ui/wizard.py`'s `_Page`).

- **Every page:** a step caption (`statCaption`, "Step 2 of 6"), a `title`, and a `subtitle`.
  One question per page.
- **Choices:** chips or segments for a handful of short answers (§6). **Choice cards** when
  each answer needs a sentence: a `cardTitle` name, one `muted` line under it, an optional
  small picture. A picked card gets `accent_tint` and an `accent` edge. Cards are a radio
  group: arrows move between them, Space picks.
- **Footer, bottom right:** Back, then the `#primary` Next (or Apply on the last page), then
  Cancel. Next stays disabled until the page has an answer. An optional step has Skip as a
  `#rowLink` on the left. One purple button per page: anything else on the page is raised.
- **Nothing is written until the review page.** Every page before it only gathers answers.
  The review page lists every change (§12) and is the only page with Apply.
- **It remembers.** Answers are kept in `config["builder"]`, so a closed builder reopens where
  it left off.
- **Esc** asks before throwing answers away, and only when there are some.
- **Keyboard:** Enter is Next when Next is enabled. Every choice is reachable with Tab and
  arrows.
- **Motion:** pages slide 14 px and fade, 200 ms, the same as a tab change. Reduce Motion
  just switches.

Tests: `test_builder_footer_order`, `test_builder_next_waits_for_an_answer`,
`test_builder_has_one_primary_per_page`.

| Control | Normal | Hover | Focus | Picked | Disabled |
| --- | --- | --- | --- | --- | --- |
| Choice card | `surface`, `border` edge | `raised` | outline | `accent_tint` fill, `accent` edge, `text` | `muted` text |

## 12. Writing to the game's files (the Bind Writer)

Void Command changes a game file only through `dudecmd/binds/writer.py`. No other code
writes to Star Citizen's folder.

- **Only `actionmaps.xml`**, and in it only `<rebind>` elements and the `<options>` children
  for inversion and curves. Never `Data.p4k`, `user.cfg`, or anything else. Save as Layout
  File writes a new file in `Controls/Mappings/` and never touches one that's there.
- **Never while the game runs.** Changes wait in a queue and the app says "Applies when Star
  Citizen closes". After the game closes and the file has been quiet for 3 s, they apply.
- **Back up first, every time**, to `<app data>/bind-backups/<channel>/`. The last 30 are
  kept, plus the very first one ("Original"). Restoring takes a backup first too.
- **Smallest change.** Only the target actions change; everything else is written back in
  the same order. Written to a temporary file in the same folder, then swapped in.
- **Checked after writing.** The file is read back with the importer. If anything other than
  the intended changes moved, the backup goes back and the player is told.
- **Shown before applying.** A review list in the player's words: the in-game action name,
  old bind → new bind, and the device. Nothing technical.
- **Undo** for 30 s in the status bar after every apply ("3 keybinds added. Undo").
- **Only the picked channel** (LIVE, PTU, EPTU, TECH-PREVIEW).

Tests: golden files in `tests/samples/writer/`, and a test that nothing outside
`dudecmd/binds/writer.py` opens a game file for writing.

## 13. Interactive overlays

Overlays are click-through and never take focus, except these two states:

- **Arrange** (exists): the mouse moves and resizes them.
- **Interactive** (new): the overlay takes the mouse (and the keyboard, for notes). It shows a
  1 px `accent` edge and a small hint saying how to leave ("Esc or Ctrl+Shift+O to return",
  with the player's real key).
- Entering interactive is always something the player did: a hotkey or a phrase. Never
  automatic.
- Leaving it (Esc, the same key again, or 20 s with no mouse or typing) puts focus back on
  the game window.
- Interactive overlays use the same look settings, arrange mode, and Overlay Preferences
  group as the others, and the same drag-by-the-grip list (§5) for reordering.
- Every overlay is hidden from OCR reads, through the overlay registry (§15).

Tests: `test_interactive_overlay_edge_contrast` (the `accent` edge against the overlay's
background passes 3:1 at every background opacity it allows),
`test_interactive_overlay_goes_passive_after_idle`.

## 14. Reading the game log

`Game.log` is read the way the binds are: only read, shared access, and forgiving.

- `dudecmd/gamelog/`: a tailer (file watching plus a 250 ms tail, never blocking the game,
  handling the file being recreated at launch) and a parser that turns known lines into
  events.
- **Patterns live in data** (`gamelog/patterns.json`, with a version), so a patch that
  changes a line is fixed by editing data.
- When a pattern the app expects hasn't matched in a session, it notes it quietly in
  Diagnostics instead of failing.
- `tools/check_gamelog.py` runs the parser over old logs after each patch.
- Nothing from the log is ever sent anywhere, and nothing is written to the log folder.

## 15. Many overlays at once (the Overlay System)

- **Each overlay is its own window**, managed together by one registry
  (`ui/overlays/manager.py`). Everything that touches every overlay goes through it,
  including the OCR mask.
- **Arrange All** shows every overlay with its handles and name. Edges snap to each other and
  to the screen (8 px). Overlapping boxes get a `warning` edge. Esc or Done saves them all.
  Each overlay's own Arrange stays.
- **Overlay Focus**: one hotkey and phrase makes every interactive overlay clickable, and puts
  them all back.
- **Hide All**: one hotkey and phrase hides every overlay, and brings back the ones that were
  showing.
- **Layouts**: a named arrangement ("Hauling", "Mining") stores which overlays show, where, and
  how big. Nothing else.
- **Stacking:** interactive above passive, and the one in use on top. An overlay whose screen
  is gone moves to the main screen.

## Words to add to WRITING.md §4

- **Keybind Builder** (the guided flow), **Suggest a Keybind**, **Bind Unbound Actions**.
- **Setup** (Keyboard & Mouse, HOTAS, HOSAS, HOSAM, HOTAM, Gamepad), always with a plain
  explanation the first time it appears on a page.
- **Situation** (Ship Flight, On Foot...), **Purpose** (Hands, Voice & Macro Pad),
  **layer** (a set of modifier keys).
- **Contract Board**, **Contract Strip**, **Read Contract**, **Notes**, **Price Check**,
  **Overlay Focus**, **Hide All**, **Arrange All**, **layout** (overlays).
- **Keybind Backups**, **Restore**, **Save as Layout File**.
