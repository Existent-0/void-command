# Jakob's testing feedback, 2026-12-11

Taken from Jakob's notes after testing the merged `main`. Status is kept here; the
progress file points to it.

## Bugs

1. **Overlays opened from Settings couldn't be clicked, typed in or dragged** (Price
   Check, Contract Board, notes). Cause: Settings is modal, so no other window took
   input. **Fixed** (e5123d8): the Open buttons step aside like Arrange.

## Status, 2026-12-11

Done (local commits on main): the overlay click bug; UEX Lookup rename and quiet first
download; a Hotkeys page; one Overlays list with a switch per overlay; OCR always on and
its page gone; every feature on by default (once for existing players); notes explained
and New Note fixed; the builder's Start Over / Add to Your Keybinds first page and
group wording; the Before_Void_Command layout kept in the game.

Then, also done:

- **First run** (3be305c): the keybinds are read as soon as the game folder is found
  or picked. A "How Do You Want to Talk?" page (Push-to-Talk, Open Mic, Wake Phrase)
  replaces the required push-to-talk key; only Push-to-Talk asks for a key.
- **Tours** (b22cabe): Getting Started runs once, without the microphone and voice
  stops setup already covered, and ends on Everything Starts On, where overlays can be
  switched off. Overlays, Keybinds and Sticks, Sequences and the Macro Pad, and Make It
  Yours are short tours of their own under Tours in the logo menu, ticked once taken.
  (They're in the logo menu rather than a Settings page: that's where the tour already
  was.)
- **Stream Deck** (a15f699): an Overlays action of its own (Contract Board, UEX Lookup,
  notes, Overlay Focus, hide or show all, each saved layout). The Void Command action
  keeps the app's own controls (Mute or Unmute, show the app, open a page). Buttons
  placed before still work.
- **Stick Setup Guide** (843b7a8): steps checked against Subliminal's Subs Curated
  Bindings setup docs and HidHide's guide. Fixes: 128 buttons and 4 continuous POV hats
  per vJoy device (it said 64 buttons); Gremlin, one install, run as
  administrator; HidHide's allow list before Enable Device Hiding, vendor software on
  the list, check with joy.cpl. New step, Which Button Is Which: live presses on the
  real stick and on vJoy, and Gremlin's Tools › Input Viewer.

- **Stick Setup Guide, round two** (Jakob, same day): vJoy devices can't share a
  button count, so 128 on device 1 and 127 on device 2 (126 on a third). No uninstall
  advice: the guide is for people new to this. No Gremlin version is named. The
  Modifier is pressed twice: the second press confirms it. A Start From a Blank Slate
  step makes the layout with every stick bind cleared (the game's and the player's
  own) and says how to load it (Options › Keybindings › Control Profiles). Pictures of
  the real windows (Configure vJoy, HidHide's two tabs, Gremlin's toolbar), with
  numbered marks matching the lines beside them; tools/make_stick_guide_images.py makes
  them from raw grabs, which stay out of the repo (the HidHide list is redrawn with
  made-up paths). The old "blank slate" file Jakob remembers wasn't found in any Code
  session here; it may have been a claude.ai chat.

- **Swap Devices** (Jakob, same day): leave R14.3 behind and don't mention it; make Gremlin's Swap Devices crystal clear. New step, Match the Profile to Your Sticks, after the starter profile: Swap Devices moves a profile's binds from the device IDs it was made with onto the devices plugged in (it doesn't touch which vJoy device they go to). Void Command reads the profile Gremlin opened last and its log, read only, and says at the top of the page whether it matches, or the exact From and To for each device. Pictures from R16.2 (Tools menu, the Swap Devices window left to left), taken with a scratch copy of the profile; Jakob's own Gremlin and profile weren't touched. R16.2 still writes `<profile version="14">`, the shape the starter profile uses.

- **First page, admin, Beta** (Jakob, same day): a Before You Start page says it takes a while, that almost everyone is glad they did it, that it's optional (Not Now, Skip on every step), and that a macro pad like a Stream Deck is another way to get more binds. Gremlin runs as administrator only if Star Citizen does (Windows blocks keys from a normal app into an admin one; vJoy buttons work either way). The guide is marked (Beta) in the menu, its title, the tour and the User Guide, until Jakob has tested it.

Still open from these notes: nothing. To check by hand on a real setup: the new Stream Deck action in the Stream
Deck app (reinstall the plug-in from Settings › Macro Pad).

## Decisions (Jakob's)

- **Rename Price Check to UEX Lookup** everywhere players see it.
- **OCR is always on.** No switch to turn it off; drop the opt-in.
- **Features are on by default** (mining scan, UEX Lookup, the Contract Board, notes).
  Players can turn things off, at the latest in the welcome tour.
- **Keep the UEX card and UEX Lookup together, and the Contract Board and its strip
  together**, in Settings and in how they're explained.

## Settings

- A **Hotkeys** page: every hotkey in one place (there are too many to spread around).
- **Overlays** page: simpler. A clear list of every overlay, on or off, with one way
  to open, move and arrange each.
- **Notes as an overlay**, explained so it's obvious how they work.

## First run

- Choose the game folder, then **check keybinds automatically**. No button.
- Don't ask about audio in both setup and the welcome tour.
- Don't require a push-to-talk key. Ask how they want to talk: push-to-talk, open
  mic, or both. Shape the rest from that.
- **Several welcome tours**, listed in Settings: getting started with voice commands,
  then separate short tours for features like mining scans and UEX Lookup. Teach a
  little at first, and let players find the rest later.

## Keybind Builder

- First question: **a brand-new set, or add to / refine what you have?** Then "what
  are you building".
- Say plainly that binding a group (emotes and so on) **adds to your keybinds**. It
  doesn't build a second layer.
- **Backups:** the player's current keybinds are saved first, as a separate file that
  is always kept. The new keybinds go into the game. Tell them where the backup is
  and how to put it back.
- Jakob wants a safe way to test the builder without risking his own binds (answered
  in chat: the builder backs up first, and Start Over / Undo puts the file back).

## Stick Setup Guide

- Much clearer, step by step, so players avoid problems.
- **vJoy first**, then **HidHide**: only the virtual sticks are seen by Star Citizen
  (and apps the player adds). Needs research (Subliminal's videos and docs). Never
  give advice that could leave a player stuck.
- Joystick Gremlin: explain how to watch inputs there so players can trace "this
  button does that".
- **Generate a Gremlin starter file:** ask the player to press the button they want
  as a modifier ("you'll hold this to give other buttons a second job"), then build a
  starter profile with it. Builds on the blank-slate keybind file made earlier.

## Contract Board

- Jakob wonders whether the box breakdown (8/4/2/1) comes from game files. It's
  worked out from the SCU amount (largest boxes first); see the answer in chat.

## Stream Deck plug-in

- A separate **Overlay button** action, so it's clear the Macro Pad can open, hide
  and arrange overlays. Today it's a general Void Command button under keybinds and
  sequences.

## UEX Lookup

- The "55 checks" when it opened was the first download of UEX's list of items: one
  call per item category, spaced out so UEX isn't flooded. It should happen quietly
  in the background, once, and say nothing unless something goes wrong.
- The price card and UEX Lookup read as two boxes doing the same job. Now they're one:
  "price check" opens UEX Lookup small, in UEX Lookup's spot and width; the UEX Lookup
  key opens it full size on the same item; closing brings the small size back while
  its 15 seconds last. Arrange All and layouts have one UEX Lookup box. Settings calls
  the switch "Small size first".
- Notes couldn't be moved in Arrange All: their bar is hidden then and the text box
  took every click. In Arrange All nothing inside an overlay takes the click now, so
  the whole box moves and its edges resize.
- The Contract Strip was a second box with no clear point. It's now the Contract
  Board's small size, like UEX Lookup: closing the board shrinks it to one line with
  the next stop, in the board's spot and width, labeled Contract Board. One box in
  Arrange All. Settings calls the switch "Next stop when closed".
- The strip is gone. The Contract Board has a pin instead (by its close button, and
  "Pinned" in Settings): pinned, the whole board stays on screen while you play,
  click-through like a pinned note. Hide All brings it back.
- Stream Deck: the Overlays button's box couldn't be clicked. That button is newer
  than the last release, so an older Void Command sends no Overlays list. The panel
  now says "This Void Command doesn't have overlay buttons yet. Update Void Command,
  then open it once." instead of a dead box.
- Settings' sidebar is wider again (210 px at least).
- Mining Signatures was cut to "I… × 6 COMMON" for a friend on 0.14.2, at a full-size
  saved width. The strip shrinks to the width it measures, and that measure didn't
  match the screen it drew on (likely two screens at different Windows scaling). It's
  measured on its own window now, has a few px spare, and widens to the saved width
  rather than cut a name short. Not confirmed on his PC yet.
- Still cut on 0.15.0. Real cause, reproduced here: with any screen at Windows scaling
  other than 100%, Qt measures text in fractions of a pixel. The strip rounded "Ice" to
  28 px and gave it exactly 28 px, its true width was a hair over, and Qt cut it to "I…".
  The strip now measures in fractions and only cuts a name too wide for the box. Checked
  with every ore and count, three text sizes, and five screen-scale mixes.
- Pinned overlays (notes, the Contract Board, UEX Lookup's pin) show only while Star
  Citizen is in front, checked twice a second; opening or arranging an overlay counts
  as in the game. Arrange All has a Pin button in the corner of the board and each note.
- The Overlays panel was still empty running from source. The real cause: the
  plug-in copied keybinds, Sequences and controls out of Void Command's lists and
  dropped the overlay buttons, so the panel never had them. It keeps them now, and a
  test runs the plug-in's own copy step on a real list.
