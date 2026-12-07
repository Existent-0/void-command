# Changelog

What's new in each version of Void Command, newest first.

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
