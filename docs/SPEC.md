# Void Command — Design Spec

2026-12-02 · Jakob

## Overview

A lightweight Windows desktop app that turns push-to-talk voice phrases into Star Citizen keybind presses, using the player's own in-game bindings. It's free, built for an org and friends, and runs fully offline.

Name: **Void Command**.

**Goals**

- Read every Star Citizen action, its category and its current binds straight from the game files, with no manual keybind entry.
- Let the user attach any number of spoken phrases to any action, and build multi-step macros.
- Reliable recognition on mid-range hardware without taking GPU time from the game.
- Short audio feedback: a "confirmed" or "repeat" clip in a selectable voice.
- Small install, no account, no cloud calls, no telemetry.

**Non-goals**

- No writing to Star Citizen's binding files. The app is strictly read-only toward the game.
- No virtual joystick or virtual controller device.
- No reading of in-game state (gear up/down, shields on/off).
- No paid features, accounts or online services.

## Scope

Version 1 targets Windows 10/11 only. The code keeps platform-specific pieces behind interfaces so a Linux build can follow without a rewrite.

| Area | v1 (Windows) | Later | Out of scope |
|---|---|---|---|
| Keybind import | Data.p4k + actionmaps.xml, auto-refresh, LIVE/PTU/EPTU/HOTFIX/TECH-PREVIEW channels | Exported layout files (`layout_*_exported.xml`) as a read-only view | Editing or writing game binds |
| Recognition | Local Whisper (faster-whisper), CPU only | Custom vocabulary tuning per user | Cloud speech services |
| Commands | Phrase → action, phrase → macro, many phrases per action | Command sets that switch by context (ship / on-foot) | Conversational or free-form AI commands |
| Input | Keyboard + mouse-button injection via scan codes | Linux injection via uinput | Virtual joystick / controller output |
| Push-to-talk | Hold-to-talk on keyboard keys and joystick buttons, any number | — | Always-on listening, wake words |
| Feedback | Pre-rendered "confirmed" / "repeat" clips, several voice packs | User-recorded packs via the same folder format | Live TTS at runtime |
| Platform | Windows installer | Linux build (Wine/Proton players) | macOS |

## Architecture

A single Python desktop app with a Qt interface. Recognition, input and import each run off the UI thread, and every platform-specific piece sits behind an interface so Linux can be added later.

The matcher is the only gate: nothing reaches the game unless a phrase clears both the score threshold and the runner-up margin.

### Stack

| Layer | Choice |
|---|---|
| Language | Python 3.12 |
| UI | PySide6 (Qt 6) |
| Speech | faster-whisper (CTranslate2), int8 |
| Matching | RapidFuzz |
| Audio in/out | sounddevice (PortAudio, WASAPI on Windows) |
| Joystick input | SDL2 via PySDL2 |
| Keyboard/mouse hooks and input | Win32 low-level hooks and `SendInput` via ctypes |
| Game files | Custom ZIP64 reader + zstandard; CryXmlB converter |
| File watching | watchdog |
| Packaging | PyInstaller (one-folder) + Inno Setup installer |

### Threads

- **UI thread** — Qt event loop only; never blocks.
- **Hook thread** — Win32 message loop for keyboard/mouse hooks; posts push-to-talk down/up events.
- **Joystick thread** — SDL event polling (~250 Hz).
- **Audio callback** — fills the ring buffer; no processing.
- **Recognition worker** — owns the Whisper model; one job at a time.
- **Executor thread** — single queue for keypresses and macros, so input never overlaps.
- **Importer worker** — runs on startup, on file changes, and on Reload.

### Platform interfaces

- `InputSender` — Windows `SendInput` now; Linux uinput later.
- `TriggerSource` — Windows hooks now; Linux evdev later. SDL joystick code is shared.
- `GameLocator` — validates a channel folder and resolves file paths on each platform.

### Repository layout

```
dudecmd/
  app.py               # entry point, wiring
  importer/            # p4k.py, cryxml.py, profile.py, actionmaps.py, localization.py, watcher.py
  speech/              # capture.py, engine.py, benchmark.py
  matching/            # normalize.py, matcher.py, conflicts.py
  input/               # base.py, keymap.py, activation.py, windows_sendinput.py
  triggers/            # base.py, windows_hooks.py, joystick_sdl.py
  macros/              # runner.py
  feedback/            # packs.py, player.py
  store/               # config.py, commands.py
  ui/                  # main_window.py, wizard.py, settings.py, tray.py, widgets/
tools/
  voice_lines.py       # voice-line scripts, ElevenLabs API, import + post-processing
  make_tone_packs.py   # synthetic tone packs (Beeps, Cockpit, Radio)
assets/voices/         # bundled packs
tests/
docs/SPEC.md           # this document
```

## Keybind import

The action list is built from three sources: the game's full default profile, the user's overrides on top, and the English labels. This is the same approach the SCStreamDeck plugin uses (it watches `actionmaps.xml`, extracts `defaultProfile.xml` and `global.ini` from `Data.p4k`, and handles named activation modes).

### Folder selection

- The user must pick the game **channel folder** on first run and can change it in Settings. No silent auto-detection.
- The picker shows the common locations as examples:
  - Channel folder: `C:\Program Files\Roberts Space Industries\StarCitizen\LIVE`
  - Binds file inside it: `<channel>\user\client\0\Profiles\default\actionmaps.xml`
- The user can add more than one channel (LIVE, PTU, EPTU, HOTFIX, TECH-PREVIEW) and choose the active one.
- Validation after picking:
  - `Data.p4k` missing → error, "This isn't a Star Citizen channel folder."
  - `actionmaps.xml` missing → warning, "No custom binds found. Showing game defaults." (Normal for a fresh install.)

### Sources and what each provides

| Source | Location | Provides |
|---|---|---|
| `defaultProfile.xml` | inside `Data.p4k` at `Data/Libs/Config/` | Every action, its action map (category), UI label key, default binds per device, activation mode, the activation-mode timing table |
| `global.ini` | inside `Data.p4k` at `Data/Localization/<language>/` | Readable names for labels and categories (`@ui_CIToggleLandingGear` → "Toggle Landing Gear") |
| `user.cfg` | channel folder | Game language (`g_language`); fall back to English |
| `actionmaps.xml` | `user\client\0\Profiles\default\` | User rebinds per device, cleared binds, device instances and product names, per-bind activation-mode overrides |

### Extraction requirements

- `Data.p4k` is a ZIP64 archive. Entries can be stored, Zstandard-compressed, or encrypted; the reader must handle all three.
- `defaultProfile.xml` may be CryEngine binary XML (CryXmlB). Detect the header and convert; also accept plain XML.
- Never extract the whole archive (it's tens of GB). Read only the central directory and the needed entries.
- Open `Data.p4k` read-only with shared read access so the game and launcher are never blocked.

### Merge rules

1. Load every action from `defaultProfile.xml` with its default binds.
2. Apply each `<rebind>` in `actionmaps.xml` over the matching action + device. An empty input (for example `kb1_ `) means the user cleared that bind.
3. Map device prefixes to readable devices: `kb1` Keyboard, `mo1` Mouse, `js1`…`js8` Joystick N (with product name from `<options>`), `gp1` Gamepad.
4. Group actions by action map, ordered and named as in the game's keybinding menu.

### Bind display

- Every bind is shown with a device badge: `[KB] RAlt + H`, `[JS2 VKB Gladiator] Button 19`, `[MOUSE] Button 4`.
- An action with several binds shows all of them, one badge each.
- Voice can only fire keyboard and mouse-button binds. Status per action:
  - **Ready** — has a keyboard or mouse-button bind.
  - **Joystick only** — bound, but not on keyboard/mouse. Greyed; tooltip: "Add a keyboard bind in-game to use this with voice."
  - **Unbound** — no binds anywhere. Greyed with an "Unbound" tag.
- Greyed actions can still have phrases saved; they activate automatically once a keyboard bind appears.

### Refresh

- Watch `actionmaps.xml` for changes (debounce ~500 ms) and reload binds live. The game writes this file when binds are saved or the game exits.
- On startup, compare `Data.p4k` size + modified time to the cached values. If changed (a patch), re-extract the defaults and labels.
- Cache extracted files per channel in `%APPDATA%\VoidCommand\cache\<channel>\`.
- Actions that appear for the first time get a "New" badge until viewed.
- If a patch removes or renames an action that has phrases, keep the command and flag it "Missing action" rather than deleting it.
- Manual **Refresh binds** button in the toolbar.

## Speech recognition

Use **faster-whisper** (Whisper on the CTranslate2 engine), English-only models, running on the CPU by default. It's free to bundle (MIT), works offline, and runs the same code on Windows and Linux.

### Model tiers

| Tier | Model | Approx. size (int8) | Use when |
|---|---|---|---|
| Light | `tiny.en` | ~40 MB | Older or low-core CPUs; benchmark too slow on Standard |
| Standard (default) | `base.en` | ~75 MB | Most machines |
| Accurate | `small.en` | ~250 MB | Strong CPU; heavy accents or noisy rooms |

- Bundle Light and Standard in the installer. Accurate is an optional download from Settings.
- Sizes are estimates; confirm against the actual converted model files during the build.

### Hardware selection

- Default device: CPU, int8. Leaves the GPU entirely to the game.
- No GPU option: recognition always runs on the CPU, so the game keeps the whole GPU.
- First-run benchmark: transcribe a bundled 2-second sample on Standard. If it takes more than 700 ms, recommend Light.
- Limit CPU threads to 4 (or half the physical cores, whichever is lower). Run the recognition worker at below-normal process priority.
- Load the model once at startup and keep it in memory.

### Audio capture

- 16 kHz mono from the selected input device.
- Keep a 300 ms in-memory pre-roll buffer so the first syllable isn't clipped when the push-to-talk button goes down late. Audio is never written to disk (except an opt-in debug mode).
- Clips under 250 ms are discarded silently (accidental tap). Clips over 8 s are cut at 8 s.
- Trim silence with the built-in voice-activity filter before decoding.

### Decoding settings

- Temperature 0, beam size 3, no timestamps.
- Bias the decoder toward the user's vocabulary by passing their command phrases as hotwords / initial prompt (cap at the model's prompt limit; rotate in the most-used phrases first).

### Latency target

Under 600 ms from button release to keypress on the Standard tier with a mid-range 6-core CPU. Show the last measured latency in the status bar.

## Command matching

Each transcript is normalized, compared against every saved phrase, and accepted only when the best match is both strong and clearly ahead of the runner-up. Anything else plays "repeat" and presses nothing.

### Normalization (applied to transcripts and saved phrases alike)

1. Lowercase; strip punctuation.
2. Convert spelled numbers to digits ("two" → "2") so "shields to 2" and "shields to two" match.
3. Remove filler words: uh, um, please, okay. The list is editable in Settings.
4. Collapse whitespace.

### Scoring

1. Exact match after normalization → accept immediately.
2. Otherwise score every phrase with RapidFuzz (weighted ratio, 0–100).
3. Accept when the top score ≥ the threshold **and** beats the second-best *different command* by ≥ 8 points.
4. Otherwise reject → play "repeat."

Sensitivity presets in Settings: Strict (threshold 90), Normal (85, default), Loose (78).

### Phrase conflicts (checked when saving)

- The same normalized phrase on two commands → blocked, with a link to the other command.
- Phrases on different commands that score ≥ 85 against each other (for example "deploy landing gear" vs "retract landing gear") → warning: "These may be confused. Consider wording that differs early in the phrase."

### Activity log

A scrolling log in the main window and a rolling text file (last 500 entries) record: time, transcript, matched command (or "no match"), score, runner-up, and latency. This is the main tool for tuning phrases.

## Execution and macros

A matched command presses the action's keyboard or mouse bind exactly the way the game expects it: right keys, right order, right hold time for the action's activation mode.

### Key injection (Windows)

- Use `SendInput` with hardware **scan codes** (`KEYEVENTF_SCANCODE`), plus the extended-key flag for right Alt/Ctrl, arrows, Insert/Delete/Home/End/PgUp/PgDn, numpad Enter and numpad divide. Virtual-key codes alone are not reliable in the game.
- Maintain a lookup table from Star Citizen key tokens (`lalt`, `rctrl`, `np_add`, `lbracket`, `f1`…) to scan codes, with unit tests covering every token found in `defaultProfile.xml`.
- Order: press modifiers → press key → hold → release key → release modifiers, 15 ms between events.
- Mouse binds: button 1–5 and wheel up/down through `SendInput` mouse events.
- Release only keys the app pressed. Never send a key-up for a key the user is physically holding.
- Setting (default on): "Only send input when Star Citizen is the active window." If the game isn't focused, skip and log it.
- If the game runs as administrator, Windows blocks input from a non-elevated app. Detect it and show: "Run Void Command as administrator to match the game."
- When an action has several keyboard binds, use the first by default; the command editor lets the user pick a specific one.

### Activation modes

Read the timing values (`pressTriggerThreshold`, `releaseTriggerThreshold`, multi-tap settings) from the activation-mode table in `defaultProfile.xml` rather than hard-coding them.

| Mode family | What the app sends |
|---|---|
| Press / tap | One press, held 40 ms (adjustable globally) |
| Double tap | Two 40 ms presses inside the game's multi-tap window |
| Hold / delayed / long hold | One press held for the game's threshold + 100 ms |
| Continuous hold (action runs while held) | One press held for a per-command duration the user sets (default 1 s) |
| Unknown mode | Treat as tap and log a warning naming the mode |

This matters when one key carries two actions (for example tap = one function, hold = another): only the correct timing triggers the intended one.

### Toggle actions

Toggle actions fire whenever a phrase matches, regardless of what the phrase implies ("deploy" on a toggle can retract).

- Detection: action name or label contains "toggle"; the user can mark or unmark any action as a toggle in the command editor.
- A toggle badge appears on the action in every list.
- When a phrase is attached to a toggle action, the editor shows this notice:

**Toggle control.** This command presses the same toggle every time it's recognized, whatever the phrase says. Saying "deploy" when the gear is already down will raise it. Bind the specific in-game actions (for example Deploy and Retract separately) to avoid mistakes, and confirm the state with on-screen indicators.

- Settings has a "Don't show again" option for the notice; the badge always stays.

### Macros

A macro is an ordered list of steps triggered by one or more phrases.

| Step type | Fields |
|---|---|
| Action | Action (chosen from the imported list), optional specific bind, optional hold-duration override |
| Wait | Duration in ms or seconds |

- Each Action step also has a "delay after" field (default 250 ms) so simple sequences don't need separate Wait steps.
- Steps are reordered by drag and drop; steps can be duplicated and disabled.
- Limits: 50 steps, 60 s total runtime. Each recognized command runs its macro exactly once: no loops, repeat counts, timers or self-triggering, and the code must enforce it.
- A step whose action has no keyboard bind is marked in the editor and skipped at runtime (logged).
- One macro runs at a time. A voice command spoken during a macro waits until it finishes (queue of 1). An **Abort macro** hotkey stops it immediately and releases any held keys.
- **Test** button: 5-second countdown so the user can switch to the game, then runs the macro.
- Example: "stealth mode" → shields off → wait 300 ms → weapons power off → wait 300 ms → coolers to minimum.

## Push-to-talk

Hold-to-talk only: recording runs while any assigned trigger is held and stops on release, which starts recognition.

- **Triggers:** any number of keyboard keys (with or without modifiers), mouse buttons 4/5, and joystick or HOTAS buttons. All triggers behave the same.
- **Keyboard and mouse:** low-level system hooks; the input still reaches the game (no suppression).
- **Joystick:** read through SDL2 with background events enabled, so buttons work while the game has focus. Devices are identified by GUID + name + button index so a trigger survives USB port changes.
- **Assigning:** "Add trigger" → "Press the button or key you want to use" → captured and shown with a device badge, same style as binds.
- **Conflict check:** if a trigger is also bound to an action in the game, warn: "This button also does *<action>* in Star Citizen. Both will happen."
- **Overlap:** pressing a second trigger while one is held does nothing extra; release of the last held trigger ends the recording.
- **Optional cue:** a short, quiet click on press (off by default) to confirm the mic is open.
- **Open Mic (opt-in, off by default):** always listening; a loudness detector cuts single utterances (over 4 s is talk and is dropped). Needs a match score of 90+, only listens while the game is in front (when that setting is on), and stays silent unless a command runs. Audio stays in memory; misses are listed on the Test page only if the user opts in, never saved.

## Audio feedback

Feedback is a short pre-recorded clip in the voice pack the user picks. Voice clips are made once with ElevenLabs from the scripts in `voice-lines/cast2/lines.csv` (5–30 lines per clip, picked at random, never the same twice in a row), imported and post-processed by `tools/voice_lines.py`, and shipped as WAV files. Three synthetic tone packs (Beeps, Cockpit, Radio) ship as well. No speech synthesis runs while the app is in use.

### Clip set per pack

| Clip | Plays when | Required |
|---|---|---|
| `confirmed` | A command matched and its input was sent | Yes |
| `repeat` | No confident match | Yes |
| `unavailable` | Phrase matched an action with no keyboard bind | Optional (falls back to `repeat`) |
| `aborted` | Macro cancelled | Optional (falls back to silence) |

A pack may include numbered variants (`confirmed_2.wav`, `confirmed_3.wav`); the app rotates them at random so repeats sound less mechanical.

### Starter packs

| Pack | Character | Voice |
|---|---|---|
| Driftwood | Laid-back stoner | Slow, raspy, mellow male |
| Haze | Dreamy stoner | Soft, airy, sleepy female |
| Jeeves | English gentleman | Polished, courteous male, dry wit |
| Officer | Crisp officer | Clear, authoritative female |
| Vanguard | Warrior | Very deep, gravelly, commanding male |
| Joe | Everyday guy | Plain, no-nonsense male |
| Duchess | English lady | Warm, well-spoken female, dry humour |
| Tactical | Tactical comms | Clipped radio talk |
| Burnout | Laid-back stoner (first cast) | Slow, drawly, good-natured male |

- Lines are written for Eleven v4, with a delivery tag on each line (for example `[Dry] Done.`); captions leave the tags out.
- Post-processing: trim silence, normalize loudness to about −16 LUFS, peak-limit, and flag clips longer than the character's limit in `cast.json`. Optional light radio filter as a per-pack setting.
- Packs are original synthetic voices; none imitates a real actor or character.

### Pack format

A folder containing `pack.json` (name, author, description, license) and the WAV files (48 kHz, 16-bit). Bundled packs live in the install folder; user packs go in `%APPDATA%\VoidCommand\voices\` and appear in the list after restart or **Rescan**. Anyone can record their own.

### Playback settings

- Output device: list from the operating system plus "System default."
- Volume slider and **Test** buttons for each clip.
- Separate on/off switches for "confirmed" and "repeat" (some players will want only failures announced).
- Clips play after push-to-talk is released, so they never end up in the recording.

## User interface

One main window built around the game's own action list, a Macros tab, a Settings dialog, a first-run wizard, and a tray icon. Dark theme by default.

### First-run wizard

1. **Game folder** — pick the channel folder (example paths shown); validate; import binds with a progress bar.
2. **Microphone** — choose input device; live level meter; "Say something" test that shows the transcript.
3. **Push-to-talk** — add at least one trigger.
4. **Recognition** — run the benchmark; recommend a tier.
5. **Voice** — pick a voice pack and output device; play both clips.

### Main window — Commands tab

- **Left: categories.** Tree of the game's action maps (Vehicles → Flight, On Foot, Mining…) with a count of actions with phrases. Search box on top.
- **Filter chips:** Ready · Joystick only · Unbound · Has phrases · Toggle · New.
- **Center: action list.** Columns: action name, binds (device badges), status, phrase count. Greyed rows for Joystick only / Unbound.
- **Right: command editor** for the selected action:
  - Phrase list: add, edit, remove; each phrase has a **Try it** mic button that records once and shows the match score.
  - Bind picker when the action has several keyboard binds.
  - Hold-duration override (continuous-hold actions only).
  - Toggle notice and toggle mark checkbox.
  - Enable/disable switch for the whole command.

### Macros tab

- List of macros (name, phrases, step count, enabled).
- Editor: name, phrases (same controls as above), step list with drag reorder, Add Action (searchable picker over the imported list), Add Wait, per-step delay field, **Test** with countdown.

### Status bar (always visible)

Listening state (Idle / Listening / Processing) · active channel · game focused yes/no · last transcript and match · last latency.

### Settings dialog

| Page | Contents |
|---|---|
| Game | Channel folders, active channel, reload binds, last import time |
| Audio | Input device, output device, input level meter, input gain |
| Push-to-talk | Trigger list, add/remove, optional press click |
| Recognition | Model tier, sensitivity preset, filler-word list, benchmark |
| Feedback | Voice pack, volume, confirmed/repeat switches, rescan packs |
| Behavior | Only send input when game focused, tap duration, abort-macro hotkey, mute-voice hotkey |
| General | Start with Windows, minimize to tray, show toggle notice, open log folder |

### Tray icon

Color shows state (grey idle, blue listening, amber processing, red muted or error). Menu: Mute voice commands, Refresh binds, Open, Quit.

### Sharing command sets

Command sets are plain `.json` files in Documents\Void Command; share one by sending the file, and load it with File → Load. Files reference **action names**, not keys, so a set shared across the org works with each player's own binds. On import, show actions that are unbound for this user.

## Visual design

Dark interface with royal purple as the accent color, plus the owner's in-game screenshots for the splash screen and backgrounds. All styling lives in a swappable theme folder, so the look can change without touching code. Final values get tuned during the UI milestone.

### Palette (starting point)

| Role | Color | Used for |
|---|---|---|
| Background | `#0E0C14` | Window base |
| Surface | `#17141F` | Panels, lists, editor |
| Raised surface | `#221D2E` | Hover, dialogs, cards |
| Border | `#2F2840` | Dividers, outlines |
| Accent (royal purple) | `#7851A9` | Primary buttons, selection, active tab, focus ring |
| Accent, deep | `#4B2A73` | Pressed states, header band |
| Accent, light | `#B497E0` | Links, accent text on dark |
| Text | `#ECE8F4` | Body text |
| Text, muted | `#9D96AE` | Labels, greyed (Unbound / Joystick only) rows |
| Success | `#3FB68B` | Ready status, "Listening" indicator |
| Warning | `#E0A23A` | Toggle badge, conflicts |
| Error | `#E05561` | Missing action, import failure |

Purple stays an accent: about 10% of the screen. Status colors are never purple, so state is always readable. Every text and background pair must meet WCAG AA contrast (4.5:1).

### Image slots

| Slot | Where it shows | Treatment | Recommended source |
|---|---|---|---|
| Splash | While the speech model loads (2–5 s) | Full image, app name and loading status bottom-left | 1920×1080, landscape screenshot |
| Main backdrop | Behind the category tree and action list | Darkened to ~15% visibility with a purple-tinted gradient so text stays readable | Wide, low-detail scene (space, horizon) |
| Wizard header | Top of each first-run step | Banner crop, 1200×240 | Ship or landscape detail |
| About page | About dialog | Full image with credits | Any |

- Screenshots should be captured with the HUD hidden.
- A Settings option turns backdrops off (performance or preference).
- Images are rotated at random from the theme's folder, so one theme can hold several screenshots per slot.

### Theme folder

`themes/<name>/` holds `theme.json` (palette, font, backdrop opacity), a Qt stylesheet (`style.qss`), and `images/splash/`, `images/backdrop/`, `images/header/`. The default "Void" theme ships in the install folder; user themes go in `%APPDATA%\VoidCommand\themes\`.

### Typography and icons

- UI font: Inter (open license), bundled. Monospace for bind badges: JetBrains Mono (open license).
- Icons: Lucide (open license), recolored from the palette.
- App icon and logo: still open.

## Data model and storage

All user data is plain JSON under `%APPDATA%\VoidCommand\`. Imported game data is a cache and can always be rebuilt.

| Path | Contents |
|---|---|
| `config.json` | Settings: channels, devices, triggers, recognition, feedback, behavior |
| `commands.json` | Voice commands and macros |
| `cache\<channel>\` | Extracted `defaultProfile.xml`, `global.ini`, parsed action index, `Data.p4k` fingerprint |
| `logs\` | Activity log (last 500 entries) and app log (rotating, 5 × 1 MB) |
| `voices\` | User voice packs |

Writes are atomic (write temp file, then rename) and keep one `.bak` of the previous version.

### Core records

- **Action** (from import, never saved by the user): `id` (action map + action name), `category`, `label`, `binds[]` (device, instance, input, modifiers, activation mode), `status` (ready / joystick_only / unbound), `is_toggle`, `is_new`.
- **Command:** `id`, `action_id`, `phrases[]`, `bind_choice` (optional), `hold_ms` (optional), `toggle_override` (optional), `enabled`.
- **Macro:** `id`, `name`, `phrases[]`, `steps[]`, `enabled`.
- **Step:** `type` (action / wait), `action_id`, `bind_choice`, `hold_ms`, `delay_after_ms` | `wait_ms`, `enabled`.

### Example `commands.json`

```
{
  "schema": 1,
  "commands": [
    {
      "id": "c_01",
      "action_id": "spaceship_general/v_toggle_landing_system",
      "phrases": ["landing gear", "deploy landing gear", "retract landing gear"],
      "enabled": true
    }
  ],
  "macros": [
    {
      "id": "m_01",
      "name": "Stealth mode",
      "phrases": ["stealth mode", "go dark"],
      "steps": [
        { "type": "action", "action_id": "spaceship_power/v_toggle_shield_power", "delay_after_ms": 300 },
        { "type": "action", "action_id": "spaceship_power/v_toggle_weapon_power", "delay_after_ms": 300 }
      ],
      "enabled": true
    }
  ]
}
```

Action IDs in the example are illustrative; use the names the importer actually finds.

## Licensing and third-party components

Every planned component allows free redistribution in a bundled app. The obligations are limited to shipping license notices, plus keeping the Qt libraries replaceable.

| Component | Role | License | Obligation |
|---|---|---|---|
| faster-whisper + CTranslate2 | Speech recognition engine | MIT | Include notice |
| Whisper model weights (CTranslate2 conversions) | Speech model | MIT (model card) | Include notice |
| ElevenLabs | Generates voice-pack clips once, outside the app | Per the creator's ElevenLabs plan (paid plans allow publishing) | Note in each pack's `pack.json` and the credits |
| PySide6 (Qt) | UI | LGPL-3.0 | Ship as separate DLLs (one-folder build, not one-file) so users can swap them; include notice |
| RapidFuzz | Fuzzy matching | MIT | Include notice |
| sounddevice + PortAudio | Audio in/out | MIT | Include notice |
| SDL2 (via PySDL2) | Joystick push-to-talk | zlib / public domain | Include notice |
| zstandard | `Data.p4k` decompression | BSD | Include notice |
| PyInstaller | Packaging | GPL with bootloader exception | None for the app's own license |
| SCStreamDeck | Reference for p4k reading and activation modes | MIT | If code is ported, keep its copyright notice |

**Star Citizen content.** The app reads game files on the user's machine and never redistributes them. Include a non-affiliation and trademark disclaimer in About, similar to the one in the SCStreamDeck plugin's manifest.

**RSI Terms of Service check** (read 2026-12-02; terms effective 2026-10-30):

- **Section IV** bans using or distributing "auto" and "macro" software programs. The terms don't define "macro." Read literally, the clause covers Stream Deck macros and voice tools alike, yet such tools are openly shared in the community, including on RSI's own Community Hub. The macro feature is the riskiest part of this app.
- **Section XIII.C / IV** bans reverse engineering, decompiling and modifying RSI software. The importer reads two config files from `Data.p4k` and never modifies anything, the same as the Stream Deck plugins. It's still a gray area.
- **Section XIII.D** covers only assets RSI designates for fansite use. Its conditions: label the work unofficial, keep RSI copyright notices, charge no fees, run no ads or sponsorships, sell no merchandise. Player-taken screenshots aren't addressed. Follow these conditions anyway.

Guardrails for this app: every command needs a deliberate push-to-talk; macros run once per command (no loops, repeats, timers or unattended triggers). Macros are on by default with no warning.

**Other voice-command tools.** No code, assets, profile formats, names or UI layouts are taken from any other voice-command product. Mapping speech to keypresses is a general technique, not something one product owns. Avoid using other products' names in branding.

**This app's own license.** Recommend MIT for the source if it's ever published; otherwise distribute the installer privately to the org. A `THIRD_PARTY_NOTICES.txt` ships in the install folder either way.

## Distribution on GitHub

Source lives in a GitHub repository; friends download the installer from the repo's **Releases** page. Nothing in this plan hits a GitHub limit.

| Topic | Rule |
|---|---|
| Installer size | ~300 MB expected. Release assets can be up to 2 GiB each, with no cap on total release size or download bandwidth. |
| Speech models | Never commit them to git (GitHub blocks files over 100 MiB). The build downloads them from Hugging Face and bakes them into the installer. |
| Star Citizen files | Never commit `Data.p4k` contents, extracted `defaultProfile.xml` or `global.ini`. Tests use small hand-made samples. `.gitignore` the cache folder. |
| Branding | No RSI or Star Citizen logos or game art in the repo or README; include the non-affiliation disclaimer. |
| Repo visibility | **Private:** each friend needs a GitHub account and must be added as a collaborator to download. **Public:** anyone with the link can download; ship the license file and third-party notices. |
| Windows SmartScreen | An unsigned new app shows "Windows protected your PC." Users click **More info → Run anyway**. The README explains this and lists SHA-256 hashes for each download. |
| Builds | GitHub Actions builds the installer on a Windows runner when a version tag is pushed and attaches it plus a hashes file to the release. |
| Updates | Check GitHub Releases on launch (the first-run wizard asks; can be turned off) and download only the components that changed, applied on restart. Still the app's only network call. Plan: `docs/UPDATES.md`. |

Recommended: start private with two or three testers, then make it public once the installer is stable.

## Risks and open items

The biggest risk is a game patch changing the `Data.p4k` format; the app must degrade gracefully rather than lose the user's commands.

| Risk | Effect | Mitigation |
|---|---|---|
| Patch changes p4k packing, encryption or the profile format | Import fails | Keep the last good cache; fall back to it with a banner; clear error with the failing step; importer has its own test suite against a saved sample |
| Antivirus flags the unsigned app (keyboard hooks + injected input + packed Python) | Friends can't install | One-folder build; publish file hashes; optional code-signing certificate later |
| Non-US keyboard layouts | Wrong key pressed | Scan-code mapping by key position; test on QWERTZ and AZERTY before wider sharing |
| Game audio bleeding into the mic | Poor recognition | Recommend a headset; silence trimming; sensitivity presets |
| Similar phrases on different commands | Wrong command fires | Runner-up margin rule; conflict warning at save time |
| Game running as administrator | Input silently ignored | Detect and prompt to run the app elevated |
| Linux build (later) | Different input and paths | Injection behind an interface; Linux uses a uinput virtual keyboard (needs a udev rule or input-group membership); channel folder sits inside the Wine prefix |

### Open items

- App icon (name decided: Void Command)
- Ask CIG support in writing whether Void Command (single commands and macros) is acceptable under ToS Section IV
- Confirm actual model file sizes and the benchmark threshold on a low-end test machine
- Pick the ElevenLabs voices for the five characters and confirm the plan allows sharing the packs
- Decide whether to buy a code-signing certificate

## Build milestones

Build the riskiest pieces first as command-line tools with tests, then wrap them in the UI. Each milestone ends with something runnable.

1. **Scaffold** — repo layout (see Architecture), Python 3.12, `pyproject.toml`, linting, pytest, a PyInstaller one-folder build that opens an empty window.
  - Done when: the build runs on a clean Windows machine.
2. **Importer CLI** — `dudecmd-import <channel folder>` writes the merged action index as JSON.
  - Done when: every action from the live game appears with category, label, binds per device, activation mode and status; tests cover CryXmlB and plain XML, cleared binds, and multiple joysticks.
3. **Input injector** — scan-code table, modifiers, mouse buttons, activation-mode timing.
  - Done when: a test window logs exactly the expected key-down/key-up sequence and timing for tap, double tap, hold and long hold.
4. **Voice pipeline (no UI)** — keyboard push-to-talk, capture with pre-roll, faster-whisper, normalizer, matcher, feedback clips.
  - Done when: saying 20 test phrases in-game fires the right binds at least 19 times, with the 600 ms latency target met on the Standard tier.
5. **Main UI** — first-run wizard, Commands tab, Settings, status bar, tray, live bind reload.
6. **Joystick push-to-talk and macros** — SDL2 triggers, macro editor and runner, abort hotkey.
7. **Voice packs** — line scripts for the five characters (ElevenLabs), an import tool that splits, trims and levels the recordings, and synthetic tone packs (Beeps, Cockpit, Radio).
8. **Release** — GitHub Actions build, installer on GitHub Releases, update check and component updates (`docs/UPDATES.md`), `THIRD_PARTY_NOTICES.txt`, export/import of command sets, a short README for the org, field test with two or three players.

When starting in Claude Code, give it this spec as `docs/SPEC.md` and ask for one milestone at a time.
