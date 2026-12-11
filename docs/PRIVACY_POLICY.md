> **Note for the owner (delete before publishing):** This is a draft, not legal advice.
> Have it reviewed before you publish it.

# Void Command Privacy Policy

Last updated: December 10, 2026

Void Command runs entirely on your PC. It has no accounts, advertising, analytics, or
telemetry, and it does not collect or transmit what you say, what appears on your screen,
or your settings. This policy describes what the app accesses, where that information is
kept, and the circumstances in which it connects to the internet.

## Information Collected

None. Void Command has no server and does not collect, harvest, or receive any personal
information or telemetry. All of the processing described below takes place on your PC.

## Microphone

Void Command uses your microphone to recognize voice commands.

- As with most applications that use a microphone, the input stream remains open while
  Void Command is running. To avoid clipping the first word of a command, the app holds the
  most recent 300 milliseconds of sound in memory, replacing it continuously.
- In Push-to-Talk mode, audio is processed only while the push-to-talk key is held. All
  other audio is discarded without being processed.
- In Open Mic or Voice Activated mode, the app listens continuously for short spoken
  commands. Sound longer than a few seconds is treated as conversation and discarded.
- Speech recognition takes place on your PC. Audio is converted to text in memory and
  discarded immediately afterward.
- Audio is never transmitted. It is never written to disk, except by an opt-in
  troubleshooting tool that you must enable yourself.

## Screen

Optical Character Recognition (OCR) is disabled by default and can be enabled or disabled
at any time in **Settings › Optical Character Recognition**.

- When enabled, Void Command captures an image of the Star Citizen window about once per
  second, and when a Sequence runs a **Click Text** or **Wait for Text** step.
- Captures are taken only while Star Citizen is the active window. Other windows are never
  captured, and Void Command's own overlays are masked before the image is read.
- Each image is processed in memory and discarded immediately afterward. Images are never
  saved or transmitted.
- OCR is available on Windows only.

## Keyboard and Mouse

Void Command monitors key and mouse button presses in order to detect your push-to-talk
key. These presses are neither stored nor logged.

When you use **Record** on the Sequences page, the keys and clicks you make in Star Citizen
are saved as steps in that Sequence, within your command set. Recording ends when you stop
it.

## Information Stored on Your PC

| Data | Windows location | Linux location |
| --- | --- | --- |
| Command sets (your phrases, Sequences, and how often each phrase is recognized) | `Documents\Void Command` | `~/Documents/Void Command` |
| Settings | `%APPDATA%\VoidCommand\config.json` | `~/.config/VoidCommand/config.json` |
| Application log (startup, errors, and status; never what you say) | `%APPDATA%\VoidCommand\logs` | `~/.config/VoidCommand/logs` |
| Keybinds read from the game's files | `%APPDATA%\VoidCommand\cache` | `~/.config/VoidCommand/cache` |
| Update downloads and a single rollback backup | `%LOCALAPPDATA%\VoidCommand\updates` | The AppImage's folder |
| Stream Deck connection file | `%LOCALAPPDATA%\VoidCommand` | Not used |
| Contracts read from the game's log, and the stop order you set | `%APPDATA%\VoidCommand\contracts.json` | `~/.config/VoidCommand/contracts.json` |
| Prices and the commodity and item list from UEX, kept so they work offline | `%APPDATA%\VoidCommand\market.sqlite` | `~/.config/VoidCommand/market.sqlite` |

The application log is limited to six files of 1 MB each. Log files and troubleshooting
output may include file paths on your PC, which can contain your Windows username. These
files remain on your PC unless you choose to share them, for example when reporting an
issue.

The Diagnostics page displays your last 500 attempts while Void Command is open. This
history is held in memory only and is cleared when the app closes.

Void Command reads Star Citizen's files to determine your keybinds. It does not modify
them.

You may delete any of these files at any time. Uninstalling Void Command on Windows removes
update downloads but retains your command sets and settings, so they are available if you
reinstall. To remove them as well, delete `Documents\Void Command` and
`%APPDATA%\VoidCommand`.

## Internet Connections

Void Command connects to the internet to provide updates and, if you turn on Price Check,
to look up prices.

- **Update checks.** At startup, Void Command asks GitHub whether a newer version is
  available. The request includes the app's version number and no information about you.
  As with any web request, GitHub receives your IP address.
- **Update downloads.** Updates are downloaded only after you select **Update**. They are
  obtained from the project's GitHub releases and verified against a digital signature
  before installation.
- **Disabling update checks.** Turn off **Automatic updates** in **Settings › General**.
  Void Command will then check for updates only when you select **Check Now** or **Check
  for Updates…** from the menu.

- **Price Check.** Price Check is disabled by default and can be enabled in **Settings ›
  Overlays › Price Check**. When enabled, Void Command asks UEX (uexcorp.space), a
  community price site, for prices only while Price Check is open or when you ask for a
  price. A request names the commodity or item, and includes the app's version number and
  no information about you; no UEX account or key is used. As with any web request, UEX
  receives your IP address. Answers are kept on your PC so they can be shown again without
  asking. Settings shows how many requests were made in the last hour and day.

Certain buttons, such as those for release notes, the project's GitHub page, and Ko-fi,
open a page in your web browser. This occurs only when you select them.

## Star Citizen

Void Command reads your keybinds from Star Citizen's files on your PC. When the Contract
Board is on (**Settings › Overlays › Contracts**), it also reads the game's log file as you
play to find the hauling contracts you have accepted. When Price Check is on, it reads the
log to learn which star system you are in, so prices start there; that is not sent to
UEX. It only reads the log; it never
changes it or writes to its folder, and what it finds stays on your PC. A future version may
also read other gameplay information that Star Citizen makes available, or send information to
the game through channels the game provides, in order to support gameplay features. Should
that change what information is exchanged or with whom, this policy will be updated before
the feature is released.

## Stream Deck

The Stream Deck connection is disabled by default. When **Allow Stream Deck buttons** is
on, Void Command accepts connections from the Stream Deck plug-in on your PC only; other
computers cannot reach it. The plug-in authenticates with a code that is regenerated each
time Void Command starts and is readable only by your Windows account. Websites open in
your browser cannot access it.

## Sharing Sequences

An exported Sequence file contains the Sequences you selected and the game actions they
perform. It does not contain your key assignments or any personal information, and it is
shared only with whoever you send it to.

## Third Parties

Void Command does not sell, share, or disclose any data, as it does not collect any.

The only external services the app contacts are GitHub, for updates, and, if you turn on
Price Check, UEX, for prices. Each one's privacy statement governs the requests it
receives. Donations made through Ko-fi are subject to
Ko-fi's privacy policy.

## Children

Void Command does not collect personal information from any user, including children.

## Changes to This Policy

If Void Command's handling of your data changes, this policy will be updated and the
change noted in the release notes for that version. The date at the top of this page
reflects the most recent revision.

## Contact

For privacy questions, open an issue on the project's
[GitHub Issues](https://github.com/Existent-0/void-command/issues) page.
