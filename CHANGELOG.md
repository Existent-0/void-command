# Changelog

What's new in each version of Void Command, newest first.

## 0.15.6 · December 18, 2026

Macro Pad key art now uses only icons Void Command is allowed to ship.

### Highlights

- **Licensed game icons, plus new Void Command designs.** Macro Pad keys now use Star Citizen icons from the set Cloud Imperium Games licenses for community tools wherever the set has one, including the icon CIG picked for each action it covers. Keys the set doesn't cover get new Void Command designs: MFD screens, targeting, on-foot weapons and gear, zoom, chat, and more. Some keys look a little different.

### Improvements

- The About window, the Donate button, and the README say who tips go to, that RSI and CIG don't collect or endorse them, and that tips come with no perks.

## 0.15.5 · December 17, 2026

Mining Signatures shows scans only while your ship is in scanning mode.

### Highlights

- **Mining Signatures reads only in scanning mode.** A scan shows only while your HUD's mode label reads SCN under SCM or NAV. Numbers on screen while you're on foot or in another mode no longer show up as scans. Signatures from hand mining on foot no longer show.
- **Tell me how it goes.** Mining Signatures shouldn't show false positives any more, but I want to make sure it isn't failing to work while you're out mining and scanning. If it misses scans, works only some of the time, or stops working, tell me (Existent_0).

### Fixes

- If the label can't be read for a moment, like against a bright sky, the scan angle under the fan-shaped icon keeps scanning mode on, whichever angle you're using.

## 0.15.4 · December 13, 2026

The Keybind Builder starts three simple ways, sets up sticks on their own, and says exactly what each button does. Mining Signatures stops counting stray HUD numbers.

### Highlights

- **Three ways to start the Keybind Builder.** The Game's Defaults, A Blank Slate, or Your Keybinds (the ones you use now, or a layout file). Wherever the game offers both, every row lets you pick Toggle, On & Off, or Both, and every row has Reset.
- **Keyboard and sticks kept apart.** A run changes only its own kind of bind, so a stick layout never touches your keyboard binds, and the other way round. Any part of the game can go on a stick, On Foot and EVA included.
- **Stick rows built around the button.** Click a row's key, then press the button or hat you want. The ⋯ menu has Use the Game Default, Reset, and Unbind. The game's stick defaults go on your main stick.
- **Shared buttons, noted.** Double binding is allowed. A row that shares a button says so, with Unbind right beside the warning to take the button from the other action.
- **Mining Signatures ignores stray numbers.** A new value has to read the same twice in the same place. Numbers inside names, numbers on panels like ammo counts, and lines with %, +, or - never count.

### Improvements

- The speed and acceleration limits ask Throttle Lever or Spring-Back Stick.
- Which Stick Is Which? shows how to identify your stick inputs in Joystick Gremlin's Input Viewer.
- Change My Keybinds is off while Star Citizen runs, with a warning that says why: the game saves its own keybinds as it closes. It turns back on by itself once the game closes. This covers the Keybind Builder, Suggest a Keybind, and Bind Unbound Actions.
- Every Keybind Builder run also saves a layout file in Controls/Mappings, so changes waiting for the game to close are never lost.
- Operator Mode and Master Mode: Cycle, Each Mode, or Both.
- Flight and driving axes: Axis, Buttons, or Both, and Invert without moving the axis again.
- The Stick Setup Guide reopens on the step you left. Its first page lists vJoy, Gremlin, and HidHide, so one restart covers all three. Its last page opens the Keybind Builder.
- Tooltips, menus, and dropdown lists have more room, a visible purple edge, and rounded corners. Long tooltips wrap.
- The Sequences list keeps its scroll position when it refreshes.

### Fixes

- A row's suggested key could change when you switched between Toggle, On & Off, or Both.
- With The Game's Defaults and two sticks, the game's buttons were copied to your main stick and also stayed on the other one. They move now.
- A hat resting off center when a stick connected counted as a press.

## 0.15.3 · December 12, 2026

The Contract Board reads contract pages in mobiGlas, notes and overlays are easier to handle over the game, and Mining Signatures keeps up and uses less of your PC.

### Highlights

- **Exact cargo and SCU from mobiGlas.** Open a contract in mobiGlas and the Contract Board reads its Primary Objectives: every cargo, SCU amount, pickup and drop-off. Read before you accept, they land on the board when you accept. A contract read this way shows in green for a few seconds, and one still missing its SCU says "open in mobiGlas for SCU". Turn it off in Settings › Contract Board › Read Contract Pages.
- **A clearer Contract Board.** Stops are split into Pick Up and Drop Off, with where each cargo goes to or comes from. A new Routes view puts the same cargo on the same route on one line. Every contract you hold shows, with bounties and the rest under Other Contracts. Nothing reads "?" any more: what the game didn't log says so, and a cargo guess from the contract's name shows as ~Stims.
- **The board keeps up with your game.** Contracts you no longer hold leave once you're back in game. After an hour away the board clears, since the server drops your contracts by then, and Clear Board at the bottom clears it any time.
- **Notes and overlays you can work with.** Notes have a top bar to switch notes, add one, pin, delete and close, and a slider for how solid each note is. Every overlay has a ◐ opacity button, overlays stay open until you press Esc or the key again, and questions like Delete Note open inside the overlay instead of behind it.
- **Mining Signatures keeps up.** Once it finds the value it reads about three times a second and follows it as you fly. It holds steady through missed reads, and it recognises big ROC gem clusters up to 24 deposits. It uses about a third less CPU, and searches less often after two minutes without a scan and in armistice zones.

### Improvements

- Every overlay in Settings › Overlays has its own Arrange button. Arrange All is at the bottom of the list.
- A Sequence can run for up to 15 minutes, waits included, instead of 90 seconds.
- UEX Lookup has a Clear button beside the search box. Its footer says UEX prices are community reported and may be incorrect.
- Macro Pad: a Show or Hide Notes button, "toggle notes" by voice, and a Name box on each button for your own words. Button presses no longer show on the Command Overlay unless you turn on Show presses on the Command Overlay in Settings › Macro Pad.
- A blank note closes by itself when you go back to the game, and a click anywhere outside a note puts it back to view.
- The Contract Board's Cargo view marks guesses with ~ and doesn't add up a total while any contract's SCU is unknown.
- Inside an overlay the pointer is a normal arrow. The move pointer shows only on the title bar.
- Joystick hotkeys use half the CPU.

### Fixes

- Typing in UEX Lookup or a note could send keys to the game, like U powering off your ship. Void Command now makes sure the overlay has the keyboard, and shows Click here to type when Windows won't hand it over.
- ✕ on a note only stopped typing and left the note on screen. It closes the note now.
- Star Citizen taking focus back as an overlay opened closed it at once, so a pinned Contract Board couldn't be clicked or moved.
- A hauling contract could show an extra stop with "?" cargo next to the real one.
- A removed contract came back when Void Command restarted.
- A joystick button set as the Contract Board or UEX Lookup key did nothing unless another joystick hotkey was set too.
- Note Look, opened from a note's Aa menu, could open behind the note and the game.
- The Contract Board and UEX Lookup could crash Void Command while they redrew.
- After an update, a shortcut or search could start the old copy kept for Roll Back, which failed with "Failed to load Python DLL". From the update after this one, the copy kept for Roll Back can't be started, and updates wait for every Void Command window and helper to close before replacing files.

## 0.15.1 · December 11, 2026

A fix for Mining Signatures on scaled screens.

### Fixes

- Mining Signatures cut short names to their first letter, like "I…" for Ice, when any screen used Windows scaling other than 100%. Names now show in full, and only a name too wide for the box is cut.

## 0.15.0 · December 11, 2026

Overlays you can click and pin, a Contract Board, UEX prices, notes over the game, and help building your keybinds.

### Highlights

- **Contract Board.** Void Command reads the game's log and lists the hauling contracts you accept, by stop, by contract, or by cargo, with the total SCU. Cross off a leg, drag a stop into your own order, and pin the board to keep it on screen while you play. Track a contract when you accept it, so the game writes its cargo to the log.
- **UEX Lookup.** Say "price check" and a name, like "price check quantainium", and UEX Lookup opens small with the best place to sell, the cheapest place to buy, and what players ask. Your UEX Lookup key opens it full size on the same item, with every shop, a commodity's best run, ships and vehicles to buy or rent, and a filter for your star system. Prices come from UEX, where players report them by hand, so check the terminal before a big trade.
- **Notes.** Notes sit over the game for routes, prices, and checklists. Type in them or say what to write, with headings, lists, check boxes, fonts, and emoji, and copy and paste both ways. Pin a note to keep it up while you play.
- **Pin, arrange, and focus overlays.** Pinned overlays show only while Star Citizen is in front, and go when you switch away. Arrange All places every overlay at once, with a Pin button on the ones you can pin. Hide All clears the screen, the Overlay Focus key opens every overlay you can click, and Layouts saves where they sit under a name you can say.
- **Keybind Builder (Beta) and Stick Setup Guide (Beta).** The Keybind Builder fills gaps in your keybinds, binds a whole group at once, or starts you fresh, and shows every change before it makes it. Stick players can set up their sticks by pressing and moving them, and the Stick Setup Guide walks through vJoy, Joystick Gremlin, and HidHide one step at a time. Both are new, so they're marked Beta.

### Improvements

- Settings saves each change as you make it. Close replaces Save and Cancel.
- Settings has a Hotkeys page, and Settings › Overlays lists every overlay with a switch. The new overlays start on.
- Suggest a Keybind finds a free key for an action, never an F key, the letter F, or your interact key. Keybind changes are backed up, with Undo, and Bind Unbound Actions binds what's left in one go.
- The File menu keeps the tools in a Tools sub-menu, and the tours are in Feature Tours. Getting Started is a short first tour.
- Macro Pad buttons work while Void Command is closed. The Stream Deck plug-in has Void Command and Overlays actions, for muting, pages, the Contract Board, UEX Lookup, notes, and layouts.
- Request Landing has its own button picture.
- The first start reads your keybinds on its own and asks how you want to talk.
- The logo's black hole breathes more slowly and smoothly.

### Fixes

- Mining Signatures could cut an ore's name to its first letter on some screens. It now measures its text on the screen it shows on, and widens rather than cut a name short.
- Contracts dropped while Void Command wasn't running leave the board about a minute after you log in.
- Overlays opened from Settings take clicks again.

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
