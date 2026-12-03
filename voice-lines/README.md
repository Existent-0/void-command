# Voice lines for the starter packs

Five characters. Each one has 20 "confirmed" lines, 20 "repeat" lines, 15 "unavailable" lines and 15 "aborted" lines, 350 lines in all. The app picks a random line each time and never plays the same one twice in a row.

| Pack | Character | Look for a voice that is… |
|---|---|---|
| Commander | Deep male, serious | Deep, mature male. Calm, authoritative, unhurried. British or neutral. |
| Officer | Female, serious | Female, composed and precise. Bridge-officer professional. British or neutral. |
| Deckhand | Male, casual | Male, relaxed and friendly. Working-crew casual. American. |
| Ops | Female, casual | Female, warm and upbeat. Quick, easygoing. American. |
| Burnout | Laid-back stoner | Male, slow and drawly, sleepy and good-natured. |

Pick voices from the ElevenLabs Voice Library, or design your own. Don't use a clone of a real actor or a known character's voice.

What's in this folder:

- `lines.csv` is every line. To change a line, edit it here and run `python tools/voice_lines.py scripts` to rebuild `paste/`.
- `paste/<Pack>/<clip>.txt` is ready to paste into ElevenLabs, with a 1.5 s break between lines.
- `voices.json` holds your voice IDs, used only by the API method.
- `recordings/<Pack>/` is where your downloaded audio goes.

## Method A: paste (no code)

You make 20 generations in all, one per character and clip.

1. In ElevenLabs **Text to Speech**, pick the character's voice and the **Eleven Multilingual v2** model. That model understands the `<break time="1.5s" />` tags between lines.
2. Suggested settings, for variety while keeping the same character:

   | Setting | Value |
   |---|---|
   | Stability | about 45% |
   | Similarity | 75% |
   | Style exaggeration | 10–20% |
   | Speaker boost | on |

3. Paste the whole of `paste/<Pack>/confirmed.txt`, generate, and listen. If a line sounds off, generate again.
4. Download the result, rename it to the clip name, and put it in the pack's folder: `recordings/<Pack>/confirmed.mp3`. MP3 or WAV both work.
5. Do the same for `repeat`, `unavailable` and `aborted`, then the next character.

The importer splits each file back into separate lines at the long breaks. It knows how many lines each file should have, warns if the count doesn't match, and warns if a pause inside a line was nearly as long as a break between lines.

## Method B: API (one command)

Each line is generated on its own, so there's nothing to split and every line gets its own take.

1. Put each character's voice ID in `voices.json`. You'll find it on the voice in ElevenLabs under **⋯ → Copy voice ID**.
2. In PowerShell:

   ```powershell
   $env:ELEVENLABS_API_KEY = "your key"
   .venv\Scripts\python.exe tools\voice_lines.py generate
   ```

   Files land in `recordings/<Pack>/confirmed_1.mp3`, `confirmed_2.mp3` and so on. Re-running skips lines that already exist. Use `--force` to redo them, and `--pack Burnout` to do a single character.

It costs roughly 5,500 characters of ElevenLabs credit for all 350 lines.

## Import

```powershell
.venv\Scripts\python.exe tools\voice_lines.py import
```

- Every character with recordings becomes a pack in `assets/voices/<pack>/`.
- Each clip is trimmed, levelled to about −16 LUFS, peak-limited to −1 dBFS and saved as 48 kHz, 16-bit WAV.
- Lines that run long are listed: more than 1.6 s, or 2.5 s for Burnout. "Unavailable" lines get 0.8 s more.
- Add `--radio` to make a second, radio-filtered copy of each pack, e.g. "Commander (Radio)".

The packs then show up under **Settings → Personality → Voice**.

## Licence note

ElevenLabs lets you use generated audio in what you publish only on a paid plan. On the free plan it's non-commercial and needs attribution. Check your plan before sharing the packs.
