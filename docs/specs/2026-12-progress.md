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
| `phase0-fixes` | Small Drifted fixes from the audit (D-1, D-3, D-4, D-10, A-1, A-2, A-3) | Merged into main |
| `epic-c-black-hole` | Epic C, all stories except C3 (not needed: see below) and C8 (needs Jakob's screen) | Merged into main |
| `epic-a-core` | Epic A engine, no UI yet: `dudecmd/binds/` (combo, contexts, occupancy, reserved keys, suggestion engine) and the A1 Bind Writer groundwork (text-surgery writer, backups, waiting queue), plus `game_running()` / `keyboard_has_altgr()` in `dudecmd/system/`. Main merged in; backups cut to the original plus the last; A8 report in `docs/specs/2026-12-a8-layers.md`. Now also A5: the Suggest a Keybind dialog, the editor card, ask-every-time apply, Save as Layout File (shape checked against his own export), and waiting keybinds applied when the game closes. Then A6 (Bind Unbound Actions), A7 (tour, one-time tip, status-bar offer), the Keybind Backups page, Undo in the status bar, and the reuse-keys switch. 693 tests pass | Epic A built; waiting on the A1 in-game check |
| `overlay-system` | O1 registry (`dudecmd/ui/overlays/manager.py`, also feeds the OCR mask), O2 Arrange All with 8 px snapping and an overlap warning, O4 Hide All (hotkeys in Settings › General and the phrase "hide overlays"), O5 named layouts (Settings › Overlays, tray, "<name> layout"), O6 screens that go away. 633 tests pass | O3 left (waits for an interactive overlay) |
| `epic-e-notepad` | Off `overlay-system`. E1 and the core of E2: notes with editing / closed states, the pin, saving (JSON plus a Markdown copy), heading/bold/italic/lists/check boxes by toolbar, shortcuts and list typing, paste rules; O3 Overlay Focus (hotkeys plus "overlay focus", "edit notes", "show notes", "hide notes"); Settings › Overlays › Notes and the tray menu. New system helpers `active_window` / `focus_window`. Then: push-to-talk keys held back while typing in a note (7A.5, Windows hook may now return 1 for our own keys only); size steps, fonts, emoji button (Win+.), Note Look with presets and the 4.5:1 check (E3); export/import and editable phrases (E4); E5 brought forward at Jakob's ask: dictation (push-to-talk writes at the cursor while typing in a note; "note, <words>" adds a line), and the clipboard both ways (Markdown as the plain text). 660 tests pass | Done but for the in-game checks |
| `epic-d-contracts` | Off `epic-e-notepad`, with `gamelog-reader` merged in. D3: global.ini objective templates become patterns (24 on LIVE), places with their system (1,673), cargo (418), RapidFuzz matching as sure/guess/unknown. D2: Contract/Leg model with sureness and source per field (hand-set never overwritten), atomic store with a 20-contract history, merge from the log, views as plain data (By Stop, By Cargo, one-place collapse, box breakdown). D1 finished: LogWatch polls Game.log every 250 ms from the main window. Checked on his last 150 logs (counts only): every hauling objective reads, every leg's place sure. D6/D7: the Contract Board overlay (By Stop / By Contract / By Cargo, cross off, drag stops to reorder, fill in ~ and ? fields, hide and remove), the passive strip (off by default), Contract Board keys, "show contracts", "hide contracts", "next stop", tray item, Settings › Overlays › Contracts. Notes and the board share one base class (`ui/overlays/panel.py`). Every test now gets its own data folder. Then: a third Macro Pad action, **Void Command** (Contract Board, next stop, notes, Overlay Focus, Hide All); contracts dropped between sessions leave the board; routes from titles; the Pyro Nyx Gateway fix; D8 (guide sections for Notes and the board, tour text, a status line on Settings › Overlays › Contracts). 709 tests pass | Done apart from D4/D5 (see Next steps) |
| `gamelog-reader` | D1 groundwork: `dudecmd/gamelog/` (patterns.json marked unverified, parser, contract tracker with dedupe/shares/ends, a tailer that never holds the log open), `tools/check_gamelog.py`. Checked against 577 of his logs: every pattern matches, shares come by id, titles lose their markup. 19 tests | Done, verified |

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

1. Nothing on the audit: all of section 5 is answered.
2. No spec questions are open.
3. (Answered: A8's proposals, in `2026-12-decisions.md`.)
4. The suggestion reasons (`WHY` in `suggest.py`) and the writer's error lines are draft
   copy for his approval.
5. A1 needs his in-game demo: write a bind to a copy, launch the game, check it took.
   Save as Layout File needs one real layout he exported from the game.
6. (Done: his actionmaps.xml, 577 Game.logs, and his Gremlin profile were read locally.)
8. The copy lint's allow list now holds only the lines he chose to keep.

## Findings worth knowing

- The game's defaults use every F1 to F12, so the F-key rule suggests none of them.
- lctrl, lshift and rshift are bound on their own in the defaults, so layers built on
  them are scored down. Layers in use by default: bare 411, lalt 46, ralt 19, rctrl 13.
- The writer keeps the file's own line endings (CRLF or LF) and reads back byte-exact.
- `epic-a-core` and `gamelog-reader` both add a `[tool.setuptools.package-data]` table
  and a `datas` line in `dudecmd.spec`; merge by hand (keep both entries).
- The Linux helpers (`game_running`, AltGr probe) are untested on real hardware.

## Next steps

1. Phase 0 is signed off and applied on main (2026-12-10): the decisions are in
   `2026-12-decisions.md`, DESIGN.md has sections 11 to 15. Epics can merge as they finish.
2. Game log: wire the tailer to a 250 ms QTimer (plus a watchdog nudge) and the
   missing-pattern warning to Diagnostics when Epic D starts (milestone 0.18). Build
   10766222 (Dec 2025) logged no HUD notifications, so the warning is real there.
3. Epic A on `epic-a-core`: done apart from the README/ARCHITECTURE/guide/privacy lines
   (Q3 wording) when it merges. Pairs stay together in Bind Unbound Actions. No
   activation-mode chooser: the profile gives each action one mode, which is kept. The
   A1 in-game check (does the game read the written keybind and load the layout file) is
   the gate before merging to main. Suggestions never use F keys, F, or the interact key.
4. Overlay System on `overlay-system`: O3 (Overlay Focus) waits for the first
   interactive overlay (Epic E notes). Layouts have no hotkey of their own yet (phrase,
   tray and Settings do it).
5. Notepad on `epic-e-notepad` is done (E1–E4, O3). Needs Jakob in game: focus goes
   back to Star Citizen when editing closes; Win+. opens the emoji picker in a note;
   a Caps Lock (or other) push-to-talk talks while typing in a note but doesn't type.
   Also: dictation into a note, and copy/paste with Discord. Later refinement: a
   push-to-talk clip is capped at 8 s (MAX_CLIP_S), about 20 words of dictation. 
6. Epic D on `epic-d-contracts`: D1–D3, D6–D8 done. Jakob (2026-12-10): reading game
   files instead of OCR is fine as an option. What the log can and can't do, from his
   577 logs (counts only):
   - Tracked contracts: every objective reads, with cargo, SCU and both places.
   - 601 of 797 hauling contracts logged no objectives at all (untracked when accepted,
     or shared). Their titles name the route ("Checkmate > Ruin Station", "to Ruin
     Station"), which now fills 319 more drop-offs (510 of 797 have one). Cargo and SCU
     stay "?" for those, to fill by hand.
   - At login the game re-announces every held contract in one burst (79 of 79 sessions,
     within 4 ms). Not re-announced = gone (322 of 328 never came back), so 60 s after
     the burst they move to history as "gone".
   **Pick up here (if wanted):** D4/D5, screen reading for untracked and shared contracts'
   cargo and SCU. Optional now: the board works from the log and titles alone. Run every
   place it reads through `board.nyx_gateway` (Jakob: on Red Wind hauling in Pyro, a
   destination showing the pickup's station twice, or a placeholder, is really Nyx
   Gateway; the fix never fired on his logs because the bug is on screen, not in the log).
   Verify in game: the guide says the game only logs objectives for a contract tracked
   when it's accepted (from the spec's research, consistent with the 601).
   Data courier objectives ("Deliver Seismic Data to …'s Freight Elevator") don't read
   yet: no cargo template covers them.
   Diagnostics: the log reader's status went on Settings › Overlays › Contracts instead
   (amber when expected lines are missing); Diagnostics is about voice timing.
   Copy on the board is Jakob's to change later ("No contracts yet. Accept one in game and
   it shows here.", the Remove confirm, "Show Them"); he said do our best for now.
   Changelog draft for the release that ships this:
   - **Contract Board.** Your hauling contracts over the game, by stop, contract or cargo,
     read from the game's log as you play. Cross off legs, reorder stops, fill in what the
     log didn't say. Open it with a key, "show contracts", the tray, or a macro pad button.
   - **Notes.** Notes over the game you can type in, with check boxes, a pin, and writing
     by voice ("take a note").
   - **Macro pad controls.** A new Void Command button for the Contract Board, next stop,
     notes, Overlay Focus and Hide All.
7. Epic F (Price Check) on `epic-f-prices`, off `epic-d-contracts`: F0–F5 done.
   - UEX's public API needs no token (Q15). Calls run only while Price Check is open or a
     price is asked for, at most one every 1.2 s, backing off on errors and 429s. Answers
     are cached in `market.sqlite` for UEX's own Cache-Control times and shown offline
     with their age. The commodity and item list is fetched while the overlay is open and
     kept 7 days; loading stops when UEX stops answering.
   - Overlay only (Q16): its own Price Check keys, tray item, macro pad control, and "price
     check" phrase. Not part of Overlay Focus. Off by default in Settings › Overlays ›
     Price Check, which also has the lookup phrases and the call counts.
   - Voice: "price check X", "price of X", "going rate for X", "how much is X" open on the
     answer, or on the choices when it's close. A command of the player's own, said in
     full, still wins. Search is local (rapidfuzz on the cached list, 12–53 ms) with 21
     aliases ("quant", "lara", "rmc", "cmat").
   - Commodities: Where to Sell / Where to Buy per SCU with demand or stock, by star
     system. Items: Where to Buy / Where to Sell. Players: 7- and 30-day averages, marked
     "a rough guide" under 3 listings, and the live listings on request. Every row has its
     age; the footer credits UEX.
   - Privacy policy, guide and README updated (the policy now also covers the game log
     the Contract Board reads, which it was missing).
   - Jakob (2026-12-10) called the first layout "text walls" and wants it professional:
     clear, segmented, intuitive, over several iterations. Second pass (abe3208): three
     tiles that sum up a pick and act as tabs, tables with aligned columns and ages
     (green under a day, amber over a week), two-column search results. Expect more
     rounds; his notes lead.
   - Quick card (his ask): "price check X" shows a passive card with the three numbers
     for 15 s, or the choices when unsure. Settings › Price Check › Quick card turns it
     off (then a spoken lookup opens Price Check).
   - F6 (c6a99bc): the star system you're in, from `<RequestLocationInventory>`
     location keys (`gamelog/places.py`; 471 of 576 sessions name one, every key maps
     but INVALID_LOCATION_ID). Price Check and the card start there.
   - Pin (4a15dda): Pin keeps one result on screen as the quick card; survives restarts
     using stored prices (no call), refreshed when Price Check opens.
   - Vehicles (b0547a4): ships and ground vehicles, buy and rent, no player market. Their
     UEX page answered 503 when checked, so Open on UEX opens UEX's vehicle list.
   - Fixed: any error made the client back off from everything and say "asked to slow
     down". Now only a 429 says that; a 4xx doesn't hold anything back.
   **Epic F is done** apart from these, all for later: Jakob's next design round;
   whether Price Check joins Overlay Focus; Open on UEX for single listings (the listing
   page URL isn't known); a Diagnostics line for UEX calls (the counts are in Settings ›
   Price Check, a deviation from 7B.9); raw ore quality notes; vehicle page links.
   **Pick up here next:** the other epics' open items (Epic B, Keybind Builder, is the
   biggest left), or Jakob's in-game checks listed above.
   Changelog draft: **Price Check.** Look up what commodities and items sell for, where,
   and what players are asking, from UEX. Type a name, or say "price check" and the name.
   Off until you turn it on.
8. **Epic B, Keybind Builder** (branch `epic-b-builder`, off `epic-a-core` with main
   merged in, since it needs Epic A's bind writer):
   - B0 (5de7a78): `binds/situations.json` (ten situations, every action map in the
     game's default profile in one of them or in `left_out`), `binds/essentials.json`
     (what matters most per situation, movement first; the toggle / on-off pairs),
     `binds/situations.py`, and `tools/check_situations.py`, which checks both against
     `defaultProfile.xml`: 0 problems on the current LIVE build. Words were already in
     WRITING.md §4.
   - B1 (14871bb, 7d9c532): the Builder shell (`ui/widgets/builder.py`, DESIGN.md §11:
     choice cards, step caption, Back/Next/Cancel, Esc asks, answers kept in
     `config["builder"]`), and `ui/keybind_builder.py`, opened from the menu
     (Keybind Builder…). Pages: what you're building (fresh from defaults / improve /
     a voice and Macro Pad set), setup (only Keyboard & Mouse enabled; sticks say "later
     update"), situations, essentials per situation (now, game default, suggested, or
     press your own), one button or two (Both puts on and off on the voice layer),
     everything else, review, then the usual ask-every-time Apply. The plan is in
     `binds/builder.py` with no Qt. On the real LIVE defaults: Fresh puts changed keys
     back, the rest step finds ~100 free voice combos for Ship Flight, under 4 s.
     End-to-end test applies to a sample channel and reads it back.
   - Deviations: the first-run wizard keeps its own QWizard; DESIGN.md says both share
     the shell, which is a later move. Essentials are one page per situation with a row
     each, not one page per action (Jakob's "compact step"); mouse binds show but stay
     as they are (the writer only writes keyboard). Step 10 (offer voice commands after)
     isn't in yet.
   **For Jakob:** run it once (menu › Keybind Builder…), ideally on a copy; the
   essentials lists and situation names are the first thing to tune.
   - B2 (b6e0ae2): **Bind a Whole Group** (Emotes, Quick Replies, Ship Screens; groups
     are data in situations.json). Picks a layer of 2+ modifiers, right-hand first (on
     the LIVE defaults: 34 emotes on Right Ctrl + Right Shift + Right Alt + 1, 2, ...).
     Step 10 is in for every goal: after Apply it offers one voice command per new
     keybind ("wave", "salute"), skipping taken or close phrases. "Add to Macro Pad" is
     just a line: once bound they're on the plug-in's list; making Stream Deck buttons
     for them is a later slice (it would mean writing a Stream Deck profile).
   - B5 (3160535): **Import a Layout File**. Lists Controls/Mappings (or Choose a File),
     ticks every situation with changes, review, apply. A taken situation matches the
     file for the device kinds it binds (listed slots copied, cleared ones cleared, the
     rest back to defaults, like loading it in game). Sticks matched by product name;
     otherwise a "Which Stick Is Which?" page. Checked read-only on Jakob's two real
     layouts: his master would change 37 slots over 6 situations (mostly defaults for
     keys changed since that export), sticks matched by name. Left out, and said on the
     page: stick axes and `<options>` curves/inversion (B4 gate), and maps no situation
     covers (camera, debug).
   - Jakob's rule (2026-12-10), now DESIGN.md §11 "Confirm by input": wherever a player
     could mix things up (which stick, which way, inverted or not), ask them to do it and
     let the input answer; a list is only the fallback; say anything assumed. First use
     (3234d81): Which Stick Is Which? listens for a press on each stick.
     `binds/devices.py` links SDL sticks to the game's js numbers by USB vendor/product
     id. On Jakob's PC both vJoy devices have the same id (and SDL sees 127 and 128
     buttons on them), so twins pair in order and the page says it's assuming:
     **check in game** that SDL's order matches Star Citizen's js1/js2 there.
   - B3 (sticks, pressed to confirm): stick setups open; Which Stick Is Which? by
     pressing; stick essentials pressed per action with inline clash + Swap; the hub
     reports hats as hat1_up etc. Clashes count only within one situation (the game's
     defaults share stick buttons across modes). Keyboard keys in stick situations stay.
     Deviations: one stick input per action; no capture of modifiers or long-press yet;
     movement essentials wait for B4 (axes, inversion by "push it as if to dive").
     **Check in game:** a pressed hat writes as js1_hat1_up and works.
   - B8, B9, B11: button-doubling card on Your Setup (Show Me How / Not Now; not
     shown when the game already sees vJoy), Stick Setup Guide (menu, Windows only;
     each step checks what it can see; Try It confirms a press arrives through vJoy),
     Setup Check as Diagnostics tips. Verified 2026-12-10: pp_resortdevices joystick 1 2
     (RSI support article), Gremlin R14 download page, BrunnerInnovation vJoy releases,
     nefarius HidHide releases. On Jakob's PC the check finds 2 vJoy with 8 axes each
     and says Gremlin isn't running (true at the time).
     Deviations: "Gremlin running without a profile on" isn't detected (no reliable
     signal without reading Gremlin's window or files); the guide's Gremlin step
     describes the Base/Modifier +30 rule in words until B10's starter files exist
     (still waiting on Jakob's Gremlin profile). B6 device maps need real button
     layouts from the makers' manuals; not guessed.
   - Gremlin-aware labels (d331bfb): Your Modifier Button (shown when the game sees
     vJoy) learns what Modifier adds by pressing a button without and then with it;
     binds read "Button 41 (11 + Modifier)". B6 device-map format, loader, checker
     and labels ("Stick 2: Trigger (Button 1)"); folder `binds/device_maps/` (the spec
     says `binds/devices/`, but `binds/devices.py` already exists). **No maps ship**:
     the makers' numbered diagrams couldn't be confirmed online, and guessing is worse
     than nothing. Jakob: a map can come from the manual PDFs or by pressing each
     button in Windows' Game Controllers panel.
   - First-run wizard moved onto the Builder shell (deviation closed).
   - B10 (Gremlin starter profiles): the gate was already met (decision Q13: Jakob
     shares his Gremlin profile, read locally). His profile is R14; the generator
     follows its shape and matches 128 of its 129 mappings (the odd one is a custom
     button 124 -> vJoy 1). Device ids come from Gremlin's own system.log. Buttons
     1-30 only (VKB sticks report 128). The layout that clears the game's stick
     defaults clears 67 on LIVE. **Check with Jakob:** load a generated profile in
     Gremlin R14 and confirm it opens and drives vJoy.
   - B4 (axes): Jakob said to finish the module, so the gate's write-up is
     `docs/specs/2026-12-b4-axes.md` (format from his file and defaultProfile.xml, and
     the plan as built) for him to review afterwards. Axes are asked for by moving them
     the way that should raise the nose (or turn right, go forward); the move sets
     invert. Live meter, said-back answer ("Pulled back to raise the nose"), list
     fallback without SDL. Invert lives in `<options type="joystick">` under the
     action's optionGroup; `OptionChange` writes it, checked before and after. Lever
     or spring for the speed and acceleration limits (the game's abs/rel pairs; the
     throttle has no relative action). Full flow on a copy of Jakob's file: 9 changes,
     read back exactly, undo restored it byte for byte, live file untouched.
     **Check with Jakob in game:** SDL's axis order matches the game's names on his
     vJoy devices; pitch and throttle go the way he moved them; strafe up/down
     positive is "rise".
   - B7: report only (`docs/specs/2026-12-b7-research.md`). Recommends not shipping
     `popular.json`: few current layouts, mostly one curator, no licenses. **Jakob
     decides.**
   - Known flaky: `test_streamdeck.py::...hands_over` fails now and then under the full
     suite (timing); passes alone.
   - 2026-12-10, at Jakob's go-ahead: every epic is merged into local `main`
     (epic-b-builder fast-forwarded, then epic-f-prices, which holds the overlays,
     notes, contracts and prices; conflicts were all keep-both). 879 tests pass; the
     app starts. The epic branches stay as they were. Then a review pass (see that
     commit): axis settings checked in layout files, the stick page's per-row clash
     check, the settings split, SQLite connections closed. Measured idle: ~1% of a
     core, no redraws at rest.
   - 2026-12-10, a player's-eye pass over the new flows (screenshots of each, both
     themes). Price Check: a one-time note that UEX prices come from players and can
     be old or wrong (Got It hides it; the footer keeps a short reminder); a
     commodity's best run (buy to sell within one system, profit a SCU and for your
     amount); an amount box that drops places that can't take or supply that much;
     tiles say when a price is over two days old; the card says "UEX has nothing for
     this" once. Keybind Builder: no step total until the route is known, so it never
     grows. Contract Board: the footer says a ? or ~ can be clicked to fix it.
     **Ideas not done, for Jakob:** the quick card's "Did you mean" as a numbered
     list you can say ("price check two"); Price Check's empty state could show
     pinned and popular trades; Notes looked fine.
   - 2026-12-11, Jakob's testing feedback: see `docs/specs/2026-12-feedback-testing.md`
     for the full list and its status.
   **Pick up here next:** Epic B is built. Left: B6 device-map data (needs verified
   button layouts), B7's decision, curves and dead zones (a later slice by the spec),
   gamepads. Otherwise Jakob's in-game checks above.
