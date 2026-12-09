# Changelog

What's new in each version of Void Command, newest first.

## 0.14.2 · December 9, 2026

Macro Pad buttons look like the game, and are quicker to set up.

### Highlights

- **A symbol on every keybind button.** Each of the 705 keyboard keybinds has a button picture: a symbol for what it does (most are the game's own), a short name like *Gear* or *Boost*, and a badge for toggle, hold, up, down, next, or previous. On and off keybinds have a light that's lit or empty. Sequence buttons show the Sequence's name.
- **Search in the plug-in.** Type part of a name, like "gear" or "shields", to find a keybind or Sequence without picking a category first.
- **Text size.** Make the names on your buttons bigger or smaller, from 75% to 200%, on every button at once or one at a time. The symbol shrinks to make room.

### Improvements

- Buttons dim while Void Command isn't running or can't run them.

## 0.14.1 · December 9, 2026

A tidier Overlays page, a calmer logo, and a quicker way to turn on Optical Character Recognition.

### Highlights

- **Overlay Preferences.** Settings › Overlays has one group for where the overlays sit and how they look, with the Arrange buttons at the top so you don't have to scroll to them.
- **Turn on Optical Character Recognition from the tour.** Its stop has a Turn On button that switches on Optical Character Recognition and mining scans.
- **A calmer logo.** The black hole breathes as a plain circle, without the wavy edge.

### Improvements

- The tour's lit boxes sit further from the window's edges, and the last one frames the logo evenly.

## 0.14.0 · December 9, 2026

Void Command can read the game's screen, your Sequences go in folders, and your keybinds go on a macro pad.

### Highlights

- **Optical Character Recognition.** Turn it on in Settings and Void Command can read the game window. Mining Signatures names a mining scan on screen in a small strip. Sequences get Click Text and Wait for Text steps, which find a button by its text, wherever it is, and a Type Text step.
- **Sequence folders.** Sort your Sequences into folders that fold away. Drag a Sequence onto a folded folder and hold it there to open it.
- **Macro Pad.** Put your keybinds and Sequences on the buttons of an Elgato Stream Deck or a VSD Stream Dock. Install the plug-in from Settings › Macro Pad.
- **Say a Command.** Add a command to an action by saying it a few times, so it matches the way you really say it.
- **A clearer overlay.** Your words show as you talk. Results show as a badge and a headline, with smaller lines under it, and a miss says what was heard and the closest command. Headline and body sizes are set separately.

### Improvements

- Color vision in Settings › Accessibility swaps the green, amber, and red status colors for ones that are easier to tell apart with red–green or blue–yellow color blindness.
- Record names your clicks from the text under them, and can record typing after a click as one Type Text step.
- Mouse steps have captions, so you can tell your clicks apart.
- Say a risky command and its confirmation phrase in one breath: "eject, confirm".
- Switches glide on and off.
- The Command and Sequence editors sit in cards, with one toolbar for steps.
- The logo's black hole breathes slowly, and light spirals into it when you point at it.
- The app and taskbar icons are bigger and simpler.
- Icons grow with the text size.
- The tour has stops for Optical Character Recognition and Macro Pad.
- Tooltips wait three quarters of a second before showing.
- A folded group in Settings › Voice stays as a one-line banner you can open.

### Fixes

- A risky command followed by the confirmation phrase no longer misses.
- Typing a number in a Sequence step no longer jumps to the next box partway through.
- Dragging Sequence steps no longer stutters.
- Settings no longer put back old values after the Steps box was resized.

## 0.13.0 · December 6, 2026

Sequences that do more, a calmer and faster window, and your own voices made easy.

### Highlights

- **Sequences do more.** Add Sequence copies other Sequences' steps in. Add Message shows a line of your own on the overlay. Click At and Slide steps click and drag at a fixed spot on screen for menus and sliders. Record now keeps your clicks, drags, and keys you hold while doing other things.
- **Say "abort".** "Cancel", "abort", and "abort sequence" stop a running Sequence or hold like your Abort key does. Pick your own phrases in Settings › Voice, or turn it off.
- **Commands overlap and chain.** Up to three commands and Sequences can run at once, and each one waits briefly for a key another is holding. Turn on Chain commands in Settings › Commands to say "landing gear and lights on" in one go.
- **A new look.** The window is flat with a live status pill at the top, and the page tabs sit in a tray that slides as you switch. Settings is six pages of simple rows with a search box.
- **Custom Voices made easy.** Settings › Sound › Custom Voices has Make a Voice and Edit Voice. Every moment is optional, you can name each line, and Add Sounds takes as many files as you like at once.

### Improvements

- Linux: the AppImage now updates itself from the update banner, from this version on. Updating from 0.12 still needs the new AppImage downloaded once.
- Record counts a key held 350 ms or longer as a hold. Anything shorter is a tap.
- Record ignores Alt+Tab, taskbar clicks, and the click on Stop. Once you press anything in Star Citizen, only what you pressed there is kept.
- Any recorded key can be a Generic Key, pressed as it is.
- Drag a Sequence by its grip to reorder the list. The row lifts and follows the mouse, and Esc puts it back.
- Wake phrases, filler words, and abort phrases are chips you can remove with ×, like your commands.
- Risky commands wait for a confirmation phrase you can change.
- The Commands list shows each action's phrases and rebuilds about twice as fast.
- Groups in the Commands list fold and stay folded, and their headings stay at the top while you scroll.
- Side panels follow your drag and glide shut or open with their arrow.
- The window no longer redraws while nothing is happening, and lists scroll more smoothly.
- The tour is shorter, and the Phrase Coach only speaks up once it sees a pattern.
- Donate is in the File menu too.
- Text boxes, disabled buttons, and selected text are easier to read.

### Fixes

- A damaged command set or settings file no longer stops Void Command from starting. It loads with defaults, and a damaged command set is copied aside first.
- Open Command Set no longer opens a shared Sequences file as an empty command set.
- Closing Void Command mid-Sequence lets go of any key the Sequence was holding.
- Diagnostics shows the phrase you actually said, not the command's first one.
- Importing a file with no new Sequences no longer shows an error.
- Labels in some dialogs no longer sit in dark boxes.
- The In-Game View button shows its full outline when picked.

## 0.12.0 · December 4, 2026

A new cast of voices, replies you can pick line by line, and Undo.

### Highlights

- **A new cast of voices.** Nine characters now answer your commands, from laid-back Driftwood and Haze to refined Jeeves and Duchess, plus Officer, Tactical, Vanguard, Joe and Burnout. Beeps, Cockpit and Radio are still there if you'd rather hear tones.
- **Pick a voice at a glance.** Every voice is a button you can hear before you choose it, grouped into characters, tones and your own voices, A to Z.
- **Choose the exact reply.** Any command or Sequence can answer in its own voice, with a different line each time or one line you pick. A play button lets you hear it first.
- **Undo and Redo.** Step back through any change to your commands and Sequences, even a deleted Sequence, with Ctrl+Z and Ctrl+Y.
- **A smaller download.** The voices now take about a fifth of the space they used to, with no loss in quality you can hear.

### Improvements

- The menu now lives under the Void Command logo in the top-left corner.
- In Settings, clicking a page shows it without unfolding its sections. Use the arrow beside a page to show or hide them.
- Donate, the coins in the bottom-right corner, opens the Void Command Ko-fi page.
- The splash screen has a new tagline: Speak into the void.
