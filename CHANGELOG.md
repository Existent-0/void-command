# Changelog

What changed in each version of Void Command. Newest first.

Each release has a short summary, then up to three sections: **Highlights** for the things most people will notice, **Improvements** for smaller changes, and **Fixes**. The Highlights are what the app shows after an update.

## 0.11.0 · December 3, 2026

A fresh coat of paint, and a lot of work on Sequences.

### Highlights

- **A cleaner, sharper look.** Keybinds now show as keycaps, status shows as a coloured dot, and buttons and menus have proper icons. The whole app is easier to read at a glance.
- **Record your Sequences.** Hit Record, press the keys yourself, and each press becomes a step with the timing you used. Key combos like Left Shift + U are recorded as one step.
- **Hold for up to 30 seconds.** Any step can now hold its key for up to 30 seconds, handy for things like holding forward. Type hold times in milliseconds or seconds, whichever is easier.
- **Settings are easier to get around.** Click a page in Settings to see its sections underneath and jump straight to the one you want.
- **More than one wake word.** With Open Mic, you can answer to "computer", "ship" or anything else you like, all at once.

### Improvements

- Set All Timings changes the hold and wait of every step at once, in the editor and while reviewing a recording.
- The recording list fills in as you press keys, and every timing can be changed before you add the steps.
- Right-click a recorded key, or press Delete, to remove a press you didn't mean. The timing of the rest stays the same.
- A new Listening page in Settings brings push-to-talk, Open Mic and wake words together.
- Tap push-to-talk to skip the wake word for a single command.
- A Sequence can now have up to 30 actions.
- Scrolling down a Settings page no longer changes a dropdown or number box that happens to be under the mouse.
- Messages in the bottom bar now appear in the middle of the window.
- The headers of the Categories and Actions lists now line up exactly.
- Updates are smaller, since more of the app is shared between versions.

### Fixes

- Clicking a step in a Sequence no longer jumps the page around.
- Selected text is easy to read again in every list and dialog.
- The Command Editor showed no binds after viewing an action that wasn't in your keybinds.

## 0.10.0 · December 3, 2026

Void Command comes to Linux.

### Highlights

- **Linux version.** Void Command now runs on Linux as a single AppImage, next to Star Citizen running in Wine or Proton. It's built for Fedora, RHEL 9 or newer, Ubuntu 22.04 or newer and most other 64-bit distros. See the README for the one-time setup.

### Improvements

- Windows and Linux now share the same code, so new features and fixes reach both at the same time.

### Fixes

- The app no longer fails to start on systems without a running audio server.

## 0.9.1 · December 3, 2026

### Improvements

- Release pages are simpler. Each version lists only the files you actually need.

## 0.9.0 · December 3, 2026

The first public release.

### Highlights

- **Voice commands from your own binds.** Void Command reads every action, its in-game name and your keybinds straight from the game's files. Give an action a spoken command and it presses the right key.
- **Sequences.** Chain several actions under one command, with full control over timing.
- **Spoken replies.** Five character voices and three tone packs, or make your own from any sound clips.
- **In-game overlay.** See what was heard and whether it worked, without leaving the game.
- **Diagnostics and phrase coach.** See exactly what was heard and matched, and get tips on commands that are easy to mix up.
- **Accessibility.** Press-to-talk, extra time for slower speech, stutter tolerance, larger text, high contrast, captions, keyboard control and more.
- **Updates in the app.** Signed updates that only download what changed, with one-click rollback.
