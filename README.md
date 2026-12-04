# Void Command

Push-to-talk voice commands for Star Citizen. Hold a key, say "landing gear", let go, and Void Command presses the bind for you, using **your own** keybinds from the game. It runs offline on your PC.

**New to Star Citizen?** Use my referral code **`STAR-KPRV-4SN6`** when you sign up.

> Void Command is an unofficial fan-made tool, not affiliated with or endorsed by Cloud Imperium Games or Roberts Space Industries. Star Citizen® is a trademark of Cloud Imperium Rights LLC.

## Install

1. Download `VoidCommand-Setup-<version>.exe` from the [latest release](../../releases/latest). It's the only file you need.
2. Run it. No administrator rights are needed; it installs for your Windows account only.
3. Windows may say **"Windows protected your PC"**, because the app isn't code-signed. Click **More info → Run anyway**. To check the download first, compare its SHA-256 with `SHA256SUMS.txt` on the release page:

   ```powershell
   Get-FileHash .\VoidCommand-Setup-0.11.0.exe
   ```

Needs Windows 10 or 11 (64-bit) and a microphone. A headset works best.

**On Linux**, download `VoidCommand-<version>-x86_64.AppImage` from the same page instead, then do the one-time [Linux Setup](#linux-setup) below. It runs on Fedora, RHEL 9 and newer, Ubuntu 22.04 and newer, and most other 64-bit distros.

## Linux Setup

Star Citizen runs on Linux through Wine or Proton (for example with the LUG helper or Lutris), and Void Command runs next to it as a normal Linux app. Linux keeps keyboards and mice private by default, so give your account access once:

1. Add yourself to the `input` group, so Void Command can see your push-to-talk key:

   ```sh
   sudo usermod -aG input $USER
   ```

2. Let that group use the virtual keyboard Void Command presses keys with:

   ```sh
   echo 'KERNEL=="uinput", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' | sudo tee /etc/udev/rules.d/60-void-command.rules
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```

3. **Log out and back in** (or restart) so the group change takes effect.
4. Make the AppImage runnable and start it:

   ```sh
   chmod +x VoidCommand-*.AppImage
   ./VoidCommand-*.AppImage
   ```

Good to know:

- **Game folder.** Pick the LIVE folder inside your Wine prefix, usually `~/Games/star-citizen/drive_c/Program Files/Roberts Space Industries/StarCitizen/LIVE`. Setup looks in the usual places for you.
- **Wayland.** Most Wayland desktops don't let apps see which window is in front, so "Only press keys while Star Citizen is the active window" is turned off there. Everything else works the same. On an X11 session it works as on Windows.
- **Tray icon.** GNOME hides tray icons unless you add the *AppIndicator and KStatusNotifierItem Support* extension. Without it, closing the window quits the app instead of hiding it.
- **"AppImages require FUSE".** Install FUSE (`sudo dnf install fuse` on Fedora), or run it with `--appimage-extract-and-run`.
- **Updates.** The app tells you when a new version is out and links to it. Download the new AppImage and replace the old one; your settings and commands stay where they are (`~/.config/VoidCommand`).

## First start

A short setup walks you through it:

1. **Game folder.** Pick your Star Citizen **LIVE** folder, for example `C:\Program Files\Roberts Space Industries\StarCitizen\LIVE`. Void Command reads your binds from it and never changes anything.
2. **Microphone.** Pick it and watch the level meter.
3. **Push-to-talk.** Pick a key, mouse button, or joystick/HOTAS button.
4. **Speech model.** Standard is right for most PCs. The speed test tells you if Light is better.
5. **Voice.** Pick who answers you: a character voice, or plain tones.
6. **Your commands.** Start from a ready set or from scratch, and choose whether to check for updates.

## Using it

- **Commands page:** every action in the game, with its bind. Click one, add a phrase or two ("gear", "landing gear"), done. Suggestions help you pick.
- **Sequences page:** chain several actions under one phrase ("stealth mode").
- **Test page:** speak and see what was heard, how close the match was, and how long each step took. Tick **Don't send commands to the game** to practise.
- **Refresh binds** (F5) after you change binds in the game. Void Command also notices changes on its own.
- **Settings:** General, Preferences, Game, Keybinds, Audio, Speech Recognition, Vocal Feedback, Overlay and Accessibility.
- **Accessibility:** press-to-talk instead of holding, stop listening after silence, patient listening, stutter tolerance, voice control of the app, "confirm" for risky commands, keep-holding commands you let go of by voice, per-phrase strict or loose matching, interface scale, text size, high contrast, reduce motion, bigger targets, colour-plus-symbol results, visual-only mode with captions, simple mode, keyboard shortcuts and screen reader names.

Tips: short phrases work best. If a command is misheard, add the misheard words as another phrase.

## Sharing command sets

Your sets are plain `.json` files in **Documents\Void Command**. Send one to a friend; they use **File → Load…**. Sets name the game action, not the key, so they work with everyone's own binds. If the friend hasn't bound some of those actions, Void Command lists them after loading.

## Updates

When it starts, Void Command asks GitHub whether a newer version is out (you can turn this off under Settings → General). If there is one, a banner offers it; nothing downloads until you click **Update**. Only the parts that changed are downloaded, usually a few MB, and they're swapped in when Void Command restarts. Your commands and settings are never touched. **Roll back** in Settings → General goes back to the previous version.

This check is the only time Void Command goes online.

## Privacy

Speech recognition runs on your PC. Nothing you say is recorded, saved or sent anywhere. Open Mic, if you turn it on, checks audio in memory and throws it away.

## Where things are

| What | Where |
|---|---|
| The app | `%LOCALAPPDATA%\Programs\VoidCommand` |
| Your command sets | `Documents\Void Command` |
| Settings, logs, cache | `%APPDATA%\VoidCommand` |
| Downloaded updates and the last backup | `%LOCALAPPDATA%\VoidCommand\updates` |

Uninstalling (Windows Settings → Apps) removes the app and downloaded updates and leaves your commands and settings.

## Troubleshooting

- **Nothing happens in the game:** check that the push-to-talk key is set, that the action has a keyboard or mouse bind, and look at the Diagnostics page. If Star Citizen runs as administrator, Void Command must too.
- **Action only bound to a joystick:** Star Citizen reads stick buttons straight from the device, so Void Command can't press them. Add a keyboard bind to the same action. Modifier combos like Left Alt + Left Shift + Q or Right Alt + Right Shift + Q give you plenty of spare binds that you never have to press by hand.
- **Often misheard:** try the Standard or Accurate model, set Sensitivity to Strict, and add alternative phrases.
- **Logs:** Settings → General → Open log folder.

## For developers

Python 3.12 on Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\python tools\fetch_models.py
.venv\Scripts\dudecmd
```

On Linux it's the same with `python3.12 -m venv .venv` and `.venv/bin/...`, plus the PortAudio library (`sudo dnf install portaudio`).

**Windows and Linux share all the code** except `dudecmd/system/`, which holds everything that differs: key presses, reading input, the game-window check, folders, start-at-login and so on. `dudecmd/system/__init__.py` lists what the rest of the app can ask for, and `windows.py` and `linux.py` each answer it. So a new feature or fix normally just works on both. Two tests keep it that way: one fails if system-specific code (like `sys.platform` or `winreg`) shows up outside `dudecmd/system/`, and one fails if one side is missing something the other has. GitHub runs every push on both Windows and Linux.

Tests: `.venv\Scripts\python -m pytest`. Lint: `ruff check .` and `ruff format .`. The design is in [docs/SPEC.md](docs/SPEC.md), updates in [docs/UPDATES.md](docs/UPDATES.md), and making a release in [docs/RELEASING.md](docs/RELEASING.md).

MIT License. Third-party parts keep their own licences; see `THIRD_PARTY_NOTICES.txt` in the install folder.
