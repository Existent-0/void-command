# Void Command

Voice commands for Star Citizen. Hold your push-to-talk key, say "landing gear", let go, and Void Command presses the right key for you. It works from your own keybinds, so there's nothing to set up twice and nothing to keep in sync.

Runs on Windows and Linux. Speech recognition happens on your PC, offline.

**New to Star Citizen?** Use my referral code **`STAR-KPRV-4SN6`** when you sign up.

> Void Command is an unofficial fan-made tool. It isn't affiliated with or endorsed by Cloud Imperium Games or Roberts Space Industries. Star Citizen® is a trademark of Cloud Imperium Rights LLC.

## Download

Grab the file for your system from the [latest release](../../releases/latest):

| System | File | What to do |
|---|---|---|
| Windows 10 or 11 (64-bit) | `VoidCommand-Setup-<version>.exe` | Run it. That's the whole install. |
| Linux (64-bit) | `VoidCommand-<version>-x86_64.AppImage` | Do the one-time [Linux Setup](#linux-setup), then run it. |

You'll also need a microphone. A headset works best.

### Windows

1. Download `VoidCommand-Setup-<version>.exe` and run it. It installs for your account only, so it doesn't ask for administrator rights.
2. Windows may show **"Windows protected your PC"**. That's because the app isn't code-signed yet. Click **More info**, then **Run anyway**.
3. Void Command opens and walks you through a short setup.

Want to check the download first? Compare its hash with the one in `SHA256SUMS.txt` on the release page:

```powershell
Get-FileHash .\VoidCommand-Setup-0.11.0.exe
```

Updates install from inside the app after that, so you only download the installer once.

### Linux Setup

Star Citizen runs on Linux through Wine or Proton (the LUG Helper, Lutris and so on), and Void Command runs alongside it as a normal Linux app. It's built for Fedora, RHEL 9 or newer, Ubuntu 22.04 or newer and most other 64-bit distros.

Linux keeps keyboards and mice private by default, so you need to give your account access once:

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

A few things worth knowing on Linux:

- **Game folder.** Point it at the LIVE folder inside your Wine prefix, usually `~/Games/star-citizen/drive_c/Program Files/Roberts Space Industries/StarCitizen/LIVE`. Setup checks the usual spots for you.
- **Wayland.** Most Wayland desktops won't tell an app which window is in front, so the "only press keys while Star Citizen is the active window" check is off there. Everything else works the same. On X11 it works just like Windows.
- **Tray icon.** GNOME hides tray icons unless you add the *AppIndicator and KStatusNotifierItem Support* extension. Without it, closing the window quits the app instead of tucking it away.
- **"AppImages require FUSE".** Install FUSE (`sudo dnf install fuse` on Fedora), or start it with `--appimage-extract-and-run`.
- **Updates.** The app lets you know when a new version is out and links to it. Download the new AppImage and replace the old one. Your settings and commands live in `~/.config/VoidCommand` and stay put.

## It reads your binds straight from the game

You don't type in a single key. Point Void Command at your Star Citizen **LIVE** folder once and it reads everything it needs from the game's own files:

- **Every action in the game**, all 750 or so, from `defaultProfile.xml` inside `Data.p4k`.
- **The names you see in game**, in your game's language, from `global.ini`.
- **Your own binds**, including anything you've changed or cleared, from your `actionmaps.xml` profile.

Change a bind in the game and Void Command picks it up on its own (or press F5 to refresh right away). It only ever reads these files. It never changes your game install, your profile or your binds.

Because commands are tied to the game action rather than a key, they keep working when you rebind something, and a command set you share with a friend works with their binds too.

## What it does

**Voice commands**
- Give any action one or more spoken commands: "gear", "landing gear", "drop the gear".
- Matching is forgiving, so close enough counts. You can make it stricter overall or per command.
- Start with an empty list and add only what you need (**Specific Mapping**), or see every action in the game and fill in as you go (**Total Mapping**).
- Push-to-talk on any key, mouse button or joystick/HOTAS button. Or go hands-free with **Open Mic**, or **Voice Activated** with a wake phrase like "computer" and an override key.
- It knows the difference between a tap and a hold. Actions the game wants held are held long enough for the game to register them.

**Sequences**
- Chain several actions under one command. Say "stealth mode" and it can cut power to weapons, drop shields and kill your lights in one go.
- Build them step by step, or hit **Record** and just press the keys yourself.
- Set how long each key is held and how long to wait between steps, in milliseconds or seconds.

**Hearing back from your ship**
- Spoken replies from five character voices, or simple tones if you'd rather keep it quiet.
- Make your own voice from any sound clips you like.
- An in-game overlay shows what it heard and whether it worked, without taking focus from the game.

**Getting it right**
- The **Diagnostics** page shows what it heard, which command it matched, how sure it was and how long each step took.
- A phrase coach points out commands that are easy to mix up or hard to recognize, with ideas for better ones.
- **Test Mode** lets you practise without sending anything to the game.

**Accessibility**
- Press-to-talk instead of holding, stop listening after a pause, extra time for slower speech, and stutter tolerance.
- Interface scale, larger text, high contrast, reduced motion and bigger buttons.
- Visual-only mode with captions, symbols alongside colours, screen reader labels and full keyboard control.
- Risky actions like Self Destruct and Eject can ask you to say "confirm" first.

## First start

Setup takes a couple of minutes:

1. **Game folder.** Pick your Star Citizen **LIVE** folder, for example `C:\Program Files\Roberts Space Industries\StarCitizen\LIVE`.
2. **Microphone.** Pick it and check the level meter moves when you talk.
3. **Push-to-talk.** Press the key or button you want to use.
4. **Speech model.** Standard suits most PCs. A quick speed test tells you if Light is the better fit for yours.
5. **Voice.** Pick a character voice or plain tones.
6. **Commands.** Start from a ready-made set or from scratch.

There's a short guided tour after that, and the full user guide is always one press of **F1** away.

## Sharing command sets

Command sets are plain `.json` files in **Documents\Void Command** (on Linux, `~/Documents/Void Command`). Send one to a friend and they open it with **File → Open Command Set**. Since sets refer to game actions rather than keys, they work with everyone's own binds. If your friend hasn't bound some of those actions, Void Command tells them which ones.

Sequences can be exported and imported on their own from the Sequences page.

## Updates

On Windows, Void Command checks GitHub for a new version when it starts. You can turn that off in Settings → General. When there's an update, a banner offers it, and nothing downloads until you say so. It only fetches the parts that changed, usually a few MB, and swaps them in when the app restarts. Your commands and settings are left alone. If you don't like a new version, **Roll Back** in Settings → General takes you back to the previous one.

Every update is signed, so the app won't install anything that didn't come from this project.

## Privacy

Speech recognition runs on your PC. Nothing you say is recorded, saved or sent anywhere. With Open Mic on, audio is checked in memory and thrown away. The update check above is the only time Void Command goes online.

## Where things are

| What | Windows | Linux |
|---|---|---|
| The app | `%LOCALAPPDATA%\Programs\VoidCommand` | wherever you keep the AppImage |
| Your command sets | `Documents\Void Command` | `~/Documents/Void Command` |
| Settings, logs and cache | `%APPDATA%\VoidCommand` | `~/.config/VoidCommand` |

Uninstalling on Windows (Settings → Apps) removes the app and any downloaded updates, and keeps your commands and settings.

## Troubleshooting

- **Nothing happens in the game.** Check that your push-to-talk key is set and that the action has a keyboard or mouse bind, then try the Diagnostics page to see what was heard. If you run Star Citizen as administrator, run Void Command as administrator too.
- **The action is only bound to a joystick.** Star Citizen reads stick buttons straight from the device, so no app can press them for you. Give the action a keyboard bind as well. Modifier combos like Left Alt + Left Shift + Q make good spare binds, since you'll never need to press them by hand.
- **It mishears a command.** Try the Standard speech model, add a second way of saying it, or set Sensitivity to Strict. Two or three words usually work better than one.
- **Logs.** Settings → General → Open Log Folder.

Found a bug or have an idea? [Open an issue](../../issues).

## For developers

Python 3.12 on Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\python tools\fetch_models.py
.venv\Scripts\dudecmd
```

On Linux it's the same with `python3.12 -m venv .venv` and `.venv/bin/...`, plus the PortAudio library (`sudo dnf install portaudio`).

Windows and Linux share all of the code except `dudecmd/system/`, which holds the parts that differ: pressing keys, reading input, checking the game window, folders, start-at-login and so on. `dudecmd/system/__init__.py` lists what the rest of the app can ask for, and `windows.py` and `linux.py` each provide it. That way a new feature or fix normally works on both without extra effort. Two tests keep it honest: one fails if platform-specific code (like `sys.platform` or `winreg`) turns up outside `dudecmd/system/`, and the other fails if one platform is missing something the other has. Every push is tested on both Windows and Linux.

Tests: `.venv\Scripts\python -m pytest`. Lint: `ruff check .` and `ruff format .`. The design lives in [docs/SPEC.md](docs/SPEC.md), the update system in [docs/UPDATES.md](docs/UPDATES.md), and the release steps in [docs/RELEASING.md](docs/RELEASING.md). Past releases are in [CHANGELOG.md](CHANGELOG.md).

Released under the MIT License. Third-party components keep their own licences; see `THIRD_PARTY_NOTICES.txt` in the install folder.
