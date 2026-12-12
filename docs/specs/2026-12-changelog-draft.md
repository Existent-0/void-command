# Changelog Draft for 0.15.2

Lines for `CHANGELOG.md`, written as each piece lands. They move into the real changelog when
the version is bumped for release (not before, so What's New and its tests stay on 0.15.1).
Every line here still needs Jakob's copy approval (spec 0A).

### Improvements

- Every overlay in Settings › Overlays has its own Arrange button, beside its switch. Arrange All is at the bottom of the list.
- Mining Signatures and Custom Messages no longer open a page that only held an Arrange button.
- A Sequence can run for up to 15 minutes, waits included, instead of 90 seconds.
- Macro Pad button presses no longer show on the Command Overlay. Turn on Show presses on the Command Overlay in Settings › Macro Pad to see them.
- Settings › Overlays › Notes has Background opacity, which sets how solid every note is.
- UEX Lookup has a Clear button beside the search box, to start again.
- Macro Pad: a Show or Hide Notes button, and "toggle notes" by voice.
- Macro Pad: each button has a Name box, to put your own words on it in place of its usual name.
- Fixed: typing in UEX Lookup or a note could send keys to the game, like U powering off your ship. Windows can refuse to hand an overlay the keyboard when it's opened by voice, a hotkey or a macro pad button. Void Command now asks more firmly, checks that it worked, and if it didn't, shows Click here to type in place of a cursor that isn't really there.
- Notes have a new top bar: a list to switch between your notes, + for a new one, a thumbtack to pin or unpin, and ✕ to close the note. Pin and Close say what they did over the game. Notes start pinned.
- Fixed: ✕ on a note only stopped typing, so the note stayed on screen. It closes the note now.
- A slider on each note's bar sets how solid it is.
- Overlays no longer close by themselves after 20 seconds. They stay open until you press Esc or the key again.
- UEX Lookup's footer reads "Prices from UEX are community reported and may be incorrect."
- A bin button on each note, beside the emoji button, deletes it after you confirm.
- A click anywhere that isn't the note puts it back to view, so it's never left half open.
- Mining Signatures recognises big ROC gem clusters, up to 24 deposits (96,000). Before, anything over 7 (28,000) showed nothing.
- A blank note closes by itself when you go back to the game.
- Mining Signatures holds steady while you scan: a missed read no longer starts it fading (it waits 4 seconds without a read), and a one-off misread no longer swaps the value.
- Mining Signatures keeps up when you fly fast: once it finds the value it reads about three times a second, follows the way the value is moving on screen, looks again straight away if it loses it, and accepts a blurred read of the number it's already showing.
- Fixed: a hauling contract could show an extra stop with "?" cargo next to the real one, when the title named the drop-off before the game's objective came in. They're one stop now, and boards that already have the extra line lose it at the contract's next update.
- Fixed: Star Citizen taking focus back as an overlay opened closed it at once, so a pinned Contract Board couldn't be clicked or moved.
- Contract Board: under each place in Stops, a PICK UP and a DROP OFF section, and each line says where the cargo goes to or comes from. Two contracts with the same title show when each was accepted.
- Contract Board: a Routes view, From → To, with the same cargo on the same route on one line.
- Contract Board: every contract you hold shows, not only hauling: bounties and the rest are listed under Other Contracts, with what the game said to do.
- Contract Board: a cargo or SCU the game didn't log says "not logged" instead of "?". The click-to-fill boxes are gone; a tip says tracking the contract usually gets its SCU logged.
- Contract Board: a cargo guess from the game's own name for the contract (~Stims), when the log doesn't say it.
- Contract Board: contracts you no longer hold leave once you're back in game, even when you hold none (they used to stay until the game announced another contract).
- Overlays: a normal arrow cursor inside; the move cursor only on the title, resize arrows on the edges.
- Contract Board and UEX Lookup: a ◐ button in the title bar opens an opacity slider (notes already had one).
- Contract Board: reads the Primary Objectives on a contract open in mobiGlas, for exact cargo, SCU, pickups and drop-offs. Read before you accept, they land on the board when you accept. Settings › Contract Board › Read Contract Pages.
- Contract Board: clears after an hour away from the game (the server drops your contracts by then); contracts the game still names come back. A Clear Board link at the bottom.
- Overlays: questions like Remove Contract and Delete Note are asked inside the overlay, so they can't open behind it.
- Contract Board: a removed contract no longer comes back when Void Command restarts.
- Fixed: a joystick button set as the Contract Board or UEX Lookup key did nothing unless another joystick hotkey was set too.
- Fixed: Note Look, opened from a note's Aa menu, could open behind the note and the game.
- Stability: crash fixes in the Contract Board and UEX Lookup; a crash log for anything Qt still crashes on.
- Lighter on your PC: screen reading uses about a third less CPU per look, and the mining scan search slows to every 2 seconds after 2 minutes without a scan. Joystick hotkeys use half the CPU.
- Mining Signatures searches every 5 seconds in an armistice zone, where nothing can be mined, and goes straight back to full speed when a scan turns up.
- Contract Board: a contract read from its mobiGlas page shows in green for a few seconds, and one missing its SCU says "open in mobiGlas for SCU" right on its row.
- Contract Board: the Cargo view no longer shows "?" for what the game didn't log.
- Contract Board: the Cargo view marks guessed cargo with ~, flashes green after a mobiGlas read like the other views, and no longer adds up a total when one contract's SCU isn't known.
- Contract Board: on a narrow board, the title shortens or steps aside instead of running under the view buttons.
- Fixed: after an update, a shortcut or search could start the old copy kept for Roll Back, which failed with "Failed to load Python DLL". The backup now keeps old programs under a name nothing can start, and the updater waits for every Void Command process to close before it swaps files. Start Menu and desktop shortcuts now share the app's taskbar identity, so pins point at the installed copy.
