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
  per vJoy device (it said 64 buttons); Gremlin R14 or newer, one install, run as
  administrator; HidHide's allow list before Enable Device Hiding, vendor software on
  the list, check with joy.cpl. New step, Which Button Is Which: live presses on the
  real stick and on vJoy, and Gremlin's Tools › Input Viewer.

- **Stick Setup Guide, round two** (Jakob, same day): vJoy devices can't share a
  button count, so 128 on device 1 and 127 on device 2 (126 on a third). No uninstall
  advice: the guide is for people new to this. Gremlin R14.3 is the version shown. The
  Modifier is pressed twice: the second press confirms it. A Start From a Blank Slate
  step makes the layout with every stick bind cleared (the game's and the player's
  own) and says how to load it (Options › Keybindings › Control Profiles). Pictures of
  the real windows (Configure vJoy, HidHide's two tabs, Gremlin R14.3's toolbar), with
  numbered marks matching the lines beside them; tools/make_stick_guide_images.py makes
  them from raw grabs, which stay out of the repo (the HidHide list is redrawn with
  made-up paths). The old "blank slate" file Jakob remembers wasn't found in any Code
  session here; it may have been a claude.ai chat.

Still open from these notes: nothing. To check by hand on a real setup: the guide's
wording against Gremlin R16's toolbar, and the new Stream Deck action in the Stream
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
