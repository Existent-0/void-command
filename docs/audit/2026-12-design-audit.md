# Design Audit, December 2026

Phase 0 of `docs/specs/2026-12-feature-spec.md`. Baseline: `main` at `0f17e51` (v0.14.2 plus
the Macro Pad picture work). Written 2026-12-10.

**What Jakob needs to do:** read section 5 (decisions) and answer each one. Nothing in
section 4 has been changed in the app yet; fixes for the small Drifted items are ready on the
`phase0-fixes` branch and only go in once you say so.

## 1. How this was done

- Every module in `dudecmd/ui/` (51 files, about 20,400 lines) and `themes/void/style.qss`
  read for object names, colors, sizes, motion, timers, and wording.
- A screenshot sweep with the sample test data in the normal theme and in High Contrast with
  larger text: the three pages, all eight Settings pages, all six wizard pages, all 16 tour
  stops, the command overlay (listening, a result, arrange mode), a custom message, About,
  the guide, and Quick Search. 51 screens in each theme.
- Every rule in DESIGN.md §1–§10 and WRITING.md §1–§5 checked against the code, plus
  ARCHITECTURE.md's layout and pipeline against the tree.
- A new copy lint (`tests/test_copy.py`, rules in `docs/copy-rules.txt`) run over every
  string in `dudecmd/ui`, the guide, and the changelog.

Statuses: **Holds** (code follows the rule), **Drifted** (code breaks the rule), **Stale**
(the rule is out of date and the code is right), **Unwritten** (a pattern the code follows
that no doc mentions).

## 2. Inventory

### Screens

| Kind | What's there |
| --- | --- |
| Main window | Top bar (logo menu, tab tray, live status pill, Refresh Binds, Mute, Settings), three pages, status bar |
| Commands page | Categories dock, action list (search, mapping drop-down, filter chips All / Current Keybinds / Has Commands / No Commands / Toggle / Unbound, columns menu), Command Editor dock |
| Sequences page | Your Sequences list (folders, grip reorder, switches), Sequence Editor |
| Diagnostics page | Hold to Talk, stat strip, Test Mode, attempts table, timeline, Phrase Coach dock |
| Settings | 8 pages: General, Voice, Sound, Commands, Overlays, Optical Character Recognition, Macro Pad, Accessibility. Old names (Keybinds, Game, Dictation, Audio, Vocal Feedback, Preferences, Screen Reading, Stream Deck) still open the right page |
| Dialogs | Action Picker, Sequence Chooser (Import/Export), Record, Set All Timings, Add Message, Text step, Voice Editor, Voice Phrase, Quick Search, Guide, About, What's New, New Set, confirm boxes |
| Wizard | 6 pages: Game Folder, Microphone, Push-to-Talk, Speech Model, Voice, Your Commands |
| Tour | 16 stops, one with Turn On (Optical Character Recognition) |
| Overlays | Command results, Custom Messages, Mining Signatures. Each its own window, click-through, arranged one at a time |
| Other | Splash, tray icon and menu, update banner, Muted and Test Mode overlays on the window |

### Components and the names that style them

The stylesheet has 103 object-name rules. In use and documented: `title`, `subtitle`,
`section`, `cardTitle`, `muted`, `warnText`, `groupTitle`, `rowName`, `rowHint`, `primary`,
`danger`, `chip`, `segment`, `rowLink`, `dockTitle`, `statCaption`.

In use but not in DESIGN.md: `editorTitle` and `titleEdit` (14 pt), `statValue` (15 pt),
`voiceName` (9.5 pt), `galleryHeading` (8.5 pt, small capitals), `stepNumber` (8 pt),
`callout` / `calloutTitle` / `calloutNote` (the Discord tip and the toggle warning),
`tip` / `tipClose` (Phrase Coach), `tourCard`, `foldButton` / `foldBanner`, `livePill`,
`navTray` / `navTab`, `keyBox` / `keyList`, `pathChip`, `okText` / `errorText`.

Rules with nothing using them any more: `#badge`, `#bigNumber`, `#brand`, `#phraseList`,
`#statTitle`, `#tipText`, `#updateBar` (finding D-10).

### Motion

| What | How long | Curve | Reduce Motion |
| --- | --- | --- | --- |
| Tab tray box slide | 220 ms | OutCubic | Off |
| Page change fade and 14 px drift | 200 ms | linear from two pictures | Off |
| Dock open and close | 180 ms | InOutCubic | **Still slides** (D-1) |
| Settings nav sections | 180 ms | InOutCubic | Off |
| Settings window fade in | 120 ms | OutCubic | Off |
| Switch knob | 160 ms | OutCubic | Off |
| Overlay fade out | 800 ms | OutCubic | Off |
| Overlay level bars | 33 ms timer while listening | — | Off |
| Logo hover glow and breath | 33 ms coarse timer, 9 s breath | sin² | Glow only |
| Splash | 16 ms timer | — | Still picture |
| Drag lift and slide (Sequences) | 16 ms timer | — | — |

Timers that run at rest: the game focus check (1 s) and the config save (15 s). Neither
redraws unless something changed, which `test_nothing_redraws_while_the_window_sits_idle`
checks.

## 3. What Void Command feels like

A dark ship's console that stays out of the way until you need it.

- **The void.** Near-black backgrounds, one step lighter for panels, one more for anything
  you can press. Royal purple is the only color with a job besides status: it marks the one
  thing to press, the thing that's selected, and section headings. Green, amber, and red
  only ever mean ran, didn't catch it, and couldn't run.
- **Flat, edge to edge.** Panels meet along 1 px lines with no gaps and no rounded corners
  in the main window. Cards and rounded boxes belong to Settings, dialogs, and callouts.
  Everything sits on a 4 px grid, and panel headings line up across columns at 48 px.
- **One thing to press.** Each panel has a single purple button for what you'd do most.
  Everything else is a quiet raised button, a link, or a chip.
- **Quiet at rest.** Nothing moves or redraws unless something changed. Animation is short
  (120 to 220 ms), eases out, and only follows something you did. Reduce Motion turns it off.
- **A crewmate's voice.** Short sentences that say what will happen to you, using the
  game's own words ("landing gear", "Borderless or Windowed mode"). No selling, no
  explaining how it's built.
- **The black hole.** The one decorative thing in the app: the logo, the splash, the tray,
  and the Macro Pad pictures. It's the only place with its own colors, gradients, and slow
  motion.
- **Everything by hand, nothing behind your back.** Every automatic thing can be done or
  undone by hand, and the app never presses a key you didn't ask for.

### Unwritten rules the code follows

These are consistent in the code and missing from the docs. Each is a candidate for DESIGN.md
(decision 1).

| # | Pattern | Where |
| --- | --- | --- |
| U-1 | The black hole art (icon, splash, Macro Pad pictures) has its own colors outside the palette | `ui/icon.py`, `ui/splash.py`, `streamdeck/keyart.py` |
| U-2 | Colors a player picks (Custom Message colors, overlay text color) are outside the palette | `ui/message_dialog.py`, `ui/overlay.py` |
| U-3 | High Contrast and Color Vision have their own palettes | `ui/access.py` |
| U-4 | Choice cards: a radio button, a `cardTitle`-weight name, and a one-line explanation, in a box that tints when picked | Wizard › Your Commands |
| U-5 | The wizard: step caption, `title`, `subtitle`, Back / Next / Cancel, Next is `#primary` | `ui/wizard.py` |
| U-6 | Callouts: a boxed tip with an icon, a title, and steps (the Discord tip), or an amber-edged warning card (the toggle warning) | `widgets/discord_tip.py`, Command Editor |
| U-7 | Small-capitals headings in galleries and column headers (`galleryHeading`, `header_font`) | Vocal Feedback, list headers |
| U-8 | The type scale has eight sizes, not the five in §4: 8, 8.5, 9, 9.5, 10 (body), 11, 14, 15 pt | `style.qss` |
| U-9 | A window opened from a row in Settings closes Settings for a moment and reopens it with your unsaved changes (Arrange) | `main_window.py` |
| U-10 | Every painted animation checks `MOTION["reduced"]`; windows check `reduce_motion(config)` | `widgets/common.py` |
| U-11 | Overlays keep a saved box on a screen that still exists, and fall back to the main screen | `ui/overlay.py` |
| U-12 | Hotkeys live in Settings › General › Hotkeys, as add/remove key lists | `ui/settings.py` |

## 4. Findings

### Design rules (DESIGN.md)

| ID | Rule | Status | Where | Proposed fix | Risk |
| --- | --- | --- | --- | --- | --- |
| D-1 | §5 Reduce Motion turns movement off | **Drifted** | `widgets/dock.py`: docks slide 180 ms with Reduce Motion on | Skip the slide when `MOTION["reduced"]`; test it | Low |
| D-2 | §5 One `#primary` per panel | **Drifted** | Wizard pages 1–4 each have two purple buttons (Read My Keybinds, Hold and say, Add, Run Speed Test, plus Next) | Make the in-page ones raised buttons, so Next is the only purple one. Decision 3 | Low |
| D-3 | §4 Text sizes are in points | **Drifted** | `#tipClose` uses 12 px | Use pt. Text size scaling handles both, so it's only consistency | Low |
| D-4 | §1 `faint` is never text someone needs to read | **Drifted** | Columns menu disabled heading (`#columnsMenu::item:disabled`) | Use `muted` | Low |
| D-5 | §4 Type table | **Stale** | Lists 5 styles; the app uses 8 sizes (U-8) | Add the missing styles to §4 | None |
| D-6 | §1 Fixed colors outside the palette | **Stale** | Lists only white text and the delete reds | Add U-1, U-2, U-3 as named exceptions | None |
| D-7 | §1 No new hex values in widgets | **Drifted** | `overlay.py` mining rarity "Rare" is `#6FA8E8` | Add a palette role, or reuse one. Decision 4 | Low |
| D-8 | §6 Dialog pattern | Holds | Export Sequences, Add Message, Set All Timings | — | — |
| D-9 | §6 The primary button is disabled until there's something to do | Holds | Sequence Chooser, Add Message | — | — |
| D-10 | §1–§4 Every rule is used | **Drifted** | 7 stylesheet rules style nothing (list in section 2) | Delete them | None |
| D-11 | §2 Contrast minimums | Holds | `test_design.py` passes in both themes | — | — |
| D-12 | §3 Every control has all its states | Holds, with a gap | No state table entry for callouts, choice cards, or the wizard's radio cards | Add with section 3 patterns | None |
| D-13 | §5 Settings on/off are a `Switch` | Holds in Settings; wizard uses a tick box ("Check for updates") | Wizard › Your Commands | Leave it (the wizard isn't a Settings page) or switch it. Decision 3 | Low |
| D-14 | §5 Nothing redraws at rest | Holds | Tested | Extend the test to the logo after hover (Epic C) | — |
| D-15 | §5 Layout, keep your place, parent first | Holds | Tested | — | — |
| D-16 | §8 Linux warnings | Holds | Mouse steps, active window, Match My Desktop | — | — |
| D-17 | §9 Icons | Holds | 24 × 24 line icons | — | — |
| D-18 | §1 No hex colors in the stylesheet except the listed ones | **Drifted** | `style.qss`: `#notice` background `#2A2112` (the toggle warning), `#primary:hover` and `#talk:hover` `#8A63BC` | Derive `warning_wash` and `accent_hover` in `derived_colors`. Decision 4 | Low |

### Words (WRITING.md)

The copy lint found five strings in the app that break a rule. The guide and the changelog are
clean. All five are on the allow list (`tests/copy-allow.txt`) until you decide, since some may
be your own wording (WRITING.md §4).

| ID | Where | Text | Rule | Suggested |
| --- | --- | --- | --- | --- |
| W-1 | Settings › Optical Character Recognition, page description | "Void Command can use optical character recognition (OCR) to read Star Citizen text on-screen, which can be used to enhance Sequence features. Enabling OCR can also support a built-in mining signature identifier, which can translate mining signatures on-screen through an overlay message." | "enhance", "can be used to", three sentences' worth in two, describes instead of saying what happens | "Reads text in the game window while it's in front. Sequences can click buttons by their text, and mining scans show their ore." (The tour's stop already says it well.) |
| W-2 | Sequences, Add tooltip | "Can be used to combine multiple sequences into a new sequence." | "Can be used to" | "Combines sequences into a new one" |
| W-3 | Tour, last stop | "...That's the tour. Enjoy the flight!" | Exclamation mark | "That's the tour. Enjoy the flight." (The spec only exempts the tour's welcome.) |
| W-4 | Donate before it's set up | "Donations aren't set up yet. Thanks for thinking of it!" | Exclamation mark | "Donations aren't set up yet. Thanks for thinking of it." |
| W-5 | Wizard › Game Folder | Browse… button | Buttons never end in … | "Browse" |

Read by hand against the spec's four reasons for a description (what the name can't say, when
it applies, what it costs, what to pick):

| ID | Where | Text | Problem | Suggested |
| --- | --- | --- | --- | --- |
| W-6 | Settings › Overlays, page description | "Customize your overlay preferences." | Announces the page, answers none of the four | No description, or "Placed over the game. Works in Borderless or Windowed mode." |
| W-7 | Settings › Accessibility › Confirmation phrase | "Your chosen confirmation phrase" | Restates the name | No hint |
| W-8 | Settings › Accessibility › Confirm risky commands | "Require a confirmation phrase for certain commands, e.g., "Eject, confirm."" | "e.g.", straight quotes where the rest of the app uses curly ones | "Say a phrase after them first: “Eject, confirm.”" |
| W-9 | Settings › Commands › Default timings | "Holds, waits and pauses." | No Oxford comma (§3) | "Holds, waits, and pauses." |
| W-10 | Settings › Sound › Custom Voices | "Provide your own voice lines." | Restates the name | "Record or pick your own lines." or none |
| W-11 | Settings › Voice › Abort Hotkey (row name) | Title Case | Row names are sentence case | "Abort hotkey" |
| W-12 | Settings › OCR switch hint | "Borderless or Windowed Mode." | "Mode" capitalized; everywhere else it's "mode" | "mode" |
| W-13 | Wizard › Microphone | "(SteelSeries Sonar, NVIDIA Broadcast...) are fine." | Three dots in a sentence | "(SteelSeries Sonar or NVIDIA Broadcast) are fine." |
| W-14 | Command Editor | "Keybind(s)" | "(s)" reads as code | "Keybinds" |
| W-15 | Settings › Sound › Miss volume / Allow concurrent commands | Hints without a full stop next to ones with | §3 | Pick one: hints end with a full stop |

### Architecture and other docs

| ID | Rule | Status | Where | Proposed fix | Risk |
| --- | --- | --- | --- | --- | --- |
| A-1 | ARCHITECTURE.md layout lists every package | **Stale** | Missing `ocr/`, `streamdeck/`, `changelog.py` | Add them | None |
| A-2 | ARCHITECTURE.md stack | **Stale** | No OCR row (onnxruntime, PP-OCRv5 models) | Add a row | None |
| A-3 | Dependencies are declared | **Unwritten** | `onnxruntime` is used directly by `ocr/engine.py` but only arrives through faster-whisper | Declare it in `pyproject.toml` | Low: a faster-whisper change could drop OCR from builds |
| A-4 | ARCHITECTURE.md "only ever reads" the game's files | Holds today; Epic A changes it | README lines 15 and 38, ARCHITECTURE.md, guide | Rewrite with Epic A (your wording, Q3) | — |
| A-5 | `service.overlay_windows` lists every overlay | Holds, by hand | `main_window.py` builds the tuple from three names | Overlay System O1 replaces it with the registry | — |
| A-6 | Platform code only in `system/` | Holds | Tested | — | — |

### Where the spec and the app disagree

The spec was written against a slightly older picture of the app. Defaults taken unless you
say otherwise:

| ID | Spec says | The app has | Default |
| --- | --- | --- | --- |
| S-1 | "Settings › Hotkeys" (Read Contract, Contract Board, Overlay Focus, Hide All) | Hotkeys live in Settings › General › Hotkeys (U-12) | Add the new hotkeys there |
| S-2 | Contracts settings "under Screen Reading" | That page is now Optical Character Recognition | Its own Contracts page, since the board works without OCR |
| S-3 | "Settings › Overlays › Notes" | Overlays is one page | A Notes group on the Overlays page, with a row per note |
| S-4 | "Overlay Preferences group" | Exists, with one Arrange per overlay | Arrange All goes at the top of it |
| S-5 | The tour's "Your Actions" stop | Text matches the spec's quote | A7 edits it |
| S-6 | Wizard footer "Back, then the #primary Next" | Back, Next, Cancel | Keep Cancel last, as in every dialog |

## 5. Decisions for Jakob

1. **Unwritten rules (U-1 to U-12):** adopt all into DESIGN.md? Default: yes, all.
2. **Stale rules (D-5, D-6, A-1, A-2):** update the docs to match the code? Default: yes.
3. **The wizard's purple buttons (D-2, D-13):** one purple button per wizard page (Next), with
   Read My Keybinds, Add, and Run Speed Test as raised buttons? This sets the rule for the
   Keybind Builder too. Default: yes, one primary.
4. **Colors outside the palette (D-7, D-18):** add an `info` color for the mining "Rare" blue,
   and derive `warning_wash` and `accent_hover` for the stylesheet's three loose hex values?
   Default: yes.
5. **Copy (W-1 to W-15):** approve, reword, or keep each. Anything you wrote yourself stays.
6. **Spec defaults (S-1 to S-6):** OK?
7. **The new shared patterns** (spec section 3) are drafted in
   `docs/audit/2026-12-design-additions.md`, ready to go into DESIGN.md once you've read
   them.

Once these are answered: the Drifted fixes merge from `phase0-fixes`, the docs get updated,
and Epic C can merge.
