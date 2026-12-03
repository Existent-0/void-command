# What was generated (Dec 2 2026)

All 350 lines, one take per line, in `recordings/<Pack>/<clip>_<n>.mp3`, ready for
`python tools/voice_lines.py import`. `voices.json` has the voice IDs filled in, so
the friend's own `generate` command works with these voices too.

## Voices (saved in DDO's ElevenLabs account → My Voices)

| Pack | Saved as | Voice ID |
|---|---|---|
| Commander | Voice Pack - Commander | JM3HimMTko3Cg2Us8TX9 |
| Officer | Voice Pack - Officer | KnM2tRx5oSskvQZxngCB |
| Deckhand | Voice Pack - Deckhand | qj3uxBN8kz5QdOm7vony |
| Ops | Voice Pack - Ops | 3bJhLxqLuFxE1SFckoWJ |
| Burnout | Voice Pack - Burnout | gzrgN2u0QorsvKJKdWUE |

- Designed with Voice Design (`eleven_ttv_v3`) from the prompts in `voice-design-prompts.md`; no reference audio.
- Voice Design gave three candidates per character. Candidate 1 was saved; all three are in
  `voice-design/<Pack>/preview_1..3.mp3`. If you prefer another, redesign that pack with
  `design --pack <Pack> --force` (old samples expire, so it makes three new ones).
- Lines: `eleven_multilingual_v2`, stability 0.45, similarity 0.75, style 0.15, speaker boost (from `voices.json`).

## Checks (`recordings/qa.csv`)

Every clip was transcribed with ElevenLabs Scribe and compared with the script, and its speech length
measured with silence trimmed. Final result: 350/350 say the scripted words.

- Retaken (best of 4 kept): Commander aborted 5, aborted 10, repeat 11, repeat 16; Officer repeat 5;
  Burnout confirmed 4, confirmed 19, aborted 1, repeat 10.
- Still over the importer's length guide (it only warns):
  - Burnout repeat 10, "I was, like… somewhere else. Again?" 3.8 s vs 2.5 s. Every take ran 3.8–4.6 s; shorten the line if it matters.
  - Officer repeat 5, "Unclear. Say again." 1.7 s vs 1.6 s.
- Burnout aborted 1 ("Whoa, okay… stopping.") came out as "Whoa. Okay. Uh, stopping.": an in-character ad-lib, kept because it fits the length.
- Burnout confirmed 19 ("Rad.") needed an unspoken lead-in ("Dude, that was totally") before it read as "rad".

`recordings/generation-log.jsonl` has each take's ElevenLabs history item ID, so any line
can be found in the account's History to regenerate or tweak by hand.

## Redoing a line

The script is `C:\Users\jacob\Downloads\voice-lines-tools\voice-batch.ts`. From a
ddo-control-center checkout root, with gcloud signed in:

```powershell
node node_modules/tsx/dist/cli.mjs "C:\Users\jacob\Downloads\voice-lines-tools\voice-batch.ts" retake --out "C:\Users\jacob\Downloads\voice-lines" --lines "Ops/confirmed/2,Burnout/repeat/10"
```

Other commands: `generate` (missing lines; `--force` redoes, `--pack X` limits), `qa`, `design`, `probe`.
After editing `lines.csv`, delete the changed clips and run `generate`.

ElevenLabs licence: commercial use of the audio needs a paid plan; this was generated on DDO's account.
