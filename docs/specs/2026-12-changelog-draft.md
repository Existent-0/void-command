# Changelog Draft for 0.15.2

Lines for `CHANGELOG.md`, written as each piece lands. They move into the real changelog when
the version is bumped for release (not before, so What's New and its tests stay on 0.15.1).
Every line here still needs Jakob's copy approval (spec 0A).

### Improvements

- Every overlay in Settings › Overlays has its own Arrange button, beside its switch. Arrange All is at the bottom of the list.
- Mining Signatures and Custom Messages no longer open a page that only held an Arrange button.
- A Sequence can run for up to 15 minutes, waits included, instead of 90 seconds.
- Macro Pad button presses no longer show on the Command Overlay. Turn on Show presses on the Command Overlay in Settings › Macro Pad to see them.
- A note stays on screen until you hide it, with Hide Note in its Aa menu. The Pin button is gone, and notes you had now all show.
- Settings › Overlays › Notes has Background opacity, which sets how solid every note is.
- UEX Lookup has a Clear button beside the search box, to start again.
- Macro Pad: a Show or Hide Notes button, and "toggle notes" by voice.
- Macro Pad: each button has a Name box, to put your own words on it in place of its usual name.
- Opening a note no longer takes the game out of focus, so its sound keeps playing. The note takes your keyboard only when you click in the text to type.
- Fixed: typing in UEX Lookup or a note could send keys to the game, like U powering off your ship. Windows can refuse to hand an overlay the keyboard when it's opened by voice, a hotkey or a macro pad button. Void Command now asks more firmly, checks that it worked, and if it didn't, shows Click here to type in place of a cursor that isn't really there.
- Fixed: open overlays closed by themselves after 20 seconds, even while you were reading or scrolling. The mouse counts as using it now, and it never closes while you're typing in it.
