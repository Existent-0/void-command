"""Voice packs from recorded lines (ElevenLabs or your own recordings).

    python tools/voice_lines.py scripts    # paste-ready text per character and clip
    python tools/voice_lines.py generate   # optional: make every line via the ElevenLabs API
    python tools/voice_lines.py import     # recordings -> assets/voices/<pack>/

Every line lives in voice-lines/lines.csv (pack, clip, n, text); edit it there. See
voice-lines/README.md for the whole workflow.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

LINES_DIR = ROOT / "voice-lines"
CSV_PATH = LINES_DIR / "lines.csv"
PASTE_DIR = LINES_DIR / "paste"
REC_DIR = LINES_DIR / "recordings"
VOICES_JSON = LINES_DIR / "voices.json"
PACKS_DIR = ROOT / "assets" / "voices"
CLIPS = ("confirmed", "repeat", "unavailable", "aborted")
AUDIO_EXT = (".mp3", ".wav", ".ogg", ".flac", ".m4a")
BREAK = '<break time="1.5s" />'

PACKS = {
    "Commander": {
        "description": "A deep male voice that sounds serious and calm.",
        "look_for": "Deep, mature male. Calm, authoritative, unhurried. British/neutral.",
        "max_s": 1.6,
    },
    "Officer": {
        "description": "A female voice that sounds serious and crisp.",
        "look_for": "Female, composed and precise. Bridge-officer professional. British/neutral.",
        "max_s": 1.6,
    },
    "Deckhand": {
        "description": "A male voice that sounds casual and friendly.",
        "look_for": "Male, relaxed and friendly. Working-crew casual. American.",
        "max_s": 1.6,
    },
    "Ops": {
        "description": "A female voice that sounds casual and upbeat.",
        "look_for": "Female, warm and upbeat. Quick, easygoing. American.",
        "max_s": 1.6,
    },
    "Burnout": {
        "description": "A laid-back, sleepy voice that never gets worked up.",
        "look_for": "Male, slow and drawly, sleepy and good-natured. Laid-back surfer energy.",
        "max_s": 2.5,
    },
}


def read_lines() -> dict[str, dict[str, list[tuple[int, str]]]]:
    out: dict = defaultdict(lambda: defaultdict(list))
    with open(CSV_PATH, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            out[row["pack"]][row["clip"]].append((int(row["n"]), row["text"].strip()))
    for clips in out.values():
        for lines in clips.values():
            lines.sort()
    return out


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


# -- scripts ----------------------------------------------------------------------------


def cmd_scripts(_args) -> None:
    lines = read_lines()
    for pack, clips in lines.items():
        for clip, items in clips.items():
            path = PASTE_DIR / pack / f"{clip}.txt"
            path.parent.mkdir(parents=True, exist_ok=True)
            text = f"\n{BREAK}\n".join(t for _, t in items) + "\n"
            path.write_text(text, encoding="utf-8")
    if not VOICES_JSON.exists():
        VOICES_JSON.write_text(
            json.dumps(
                {
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {
                        "stability": 0.45,
                        "similarity_boost": 0.75,
                        "style": 0.15,
                        "use_speaker_boost": True,
                    },
                    "packs": {
                        p: {"voice_id": "", "look_for": m["look_for"]} for p, m in PACKS.items()
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    n = sum(len(v) for c in lines.values() for v in c.values())
    print(f"Wrote {PASTE_DIR} ({n} lines).")


# -- generate (ElevenLabs API) ----------------------------------------------------------


def cmd_generate(args) -> None:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("Set ELEVENLABS_API_KEY first (your key from elevenlabs.io → Profile → API key).")
    cfg = json.loads(VOICES_JSON.read_text(encoding="utf-8"))
    lines = read_lines()
    wanted = set(args.pack or lines)
    for pack, clips in lines.items():
        if pack not in wanted:
            continue
        voice = cfg["packs"].get(pack, {}).get("voice_id")
        if not voice:
            print(f"Skipping {pack}: no voice_id in {VOICES_JSON.name}.")
            continue
        for clip, items in clips.items():
            for n, text in items:
                out = REC_DIR / pack / f"{clip}_{n}.mp3"
                if out.exists() and not args.force:
                    continue
                body = json.dumps(
                    {
                        "text": text,
                        "model_id": cfg.get("model_id", "eleven_multilingual_v2"),
                        "voice_settings": cfg.get("voice_settings", {}),
                    }
                ).encode()
                req = urllib.request.Request(
                    f"https://api.elevenlabs.io/v1/text-to-speech/{voice}"
                    "?output_format=mp3_44100_128",
                    data=body,
                    headers={
                        "xi-api-key": key,
                        "Content-Type": "application/json",
                        "Accept": "audio/mpeg",
                    },
                )
                for attempt in range(4):
                    try:
                        with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
                            data = r.read()
                        break
                    except urllib.error.HTTPError as e:
                        if e.code == 429 and attempt < 3:
                            time.sleep(5 * (attempt + 1))
                            continue
                        sys.exit(f"{pack} {clip} {n}: HTTP {e.code} {e.read()[:300]!r}")
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
                print(f"{pack:10} {clip:12} {n:>2}  {text}")
    print("Done. Now run:  python tools/voice_lines.py import")


# -- import -----------------------------------------------------------------------------


def _find_take(folder: Path, clip: str) -> Path | None:
    """A single long take for a clip: confirmed.mp3, or any file whose name has the clip."""
    files = [p for p in folder.iterdir() if p.suffix.lower() in AUDIO_EXT]
    for p in files:
        if p.stem.lower() == clip:
            return p
    hits = [p for p in files if clip in p.stem.lower() and not re.search(r"_\d+$", p.stem)]
    return hits[0] if len(hits) == 1 else None


def _per_line(folder: Path, clip: str) -> dict[int, Path]:
    out = {}
    for p in folder.iterdir():
        m = re.fullmatch(rf"{clip}_(\d+)", p.stem.lower())
        if m and p.suffix.lower() in AUDIO_EXT:
            out[int(m.group(1))] = p
    return out


def cmd_import(args) -> None:
    from dudecmd.feedback import postprocess as pp

    lines = read_lines()
    problems: list[str] = []
    made = 0
    rec_dir = Path(args.recordings) if args.recordings else REC_DIR
    packs_dir = Path(args.out) if args.out else PACKS_DIR
    for pack, clips in lines.items():
        src = rec_dir / pack
        if not src.is_dir():
            continue
        meta = PACKS.get(pack, {"description": "", "max_s": 2.0})
        dest = packs_dir / slug(pack + (" radio" if args.radio else ""))
        clips_out: dict[str, list] = {}
        for clip in CLIPS:
            expected = clips.get(clip, [])
            singles = _per_line(src, clip)
            if singles:
                takes = [pp.decode(singles[k]) for k in sorted(singles)]
            else:
                take = _find_take(src, clip)
                if take is None:
                    if expected:
                        problems.append(f"{pack}/{clip}: no recording found")
                    continue
                audio = pp.decode(take)
                takes = pp.split_on_silence(audio, expected=len(expected) or None)
                if expected and len(takes) != len(expected):
                    problems.append(
                        f"{pack}/{clip}: found {len(takes)} lines in {take.name}, "
                        f"expected {len(expected)}. Check the pauses between lines."
                    )
                elif expected and pp.split_margin(audio, len(expected)) < 1.3:
                    problems.append(
                        f"{pack}/{clip}: the breaks between lines in {take.name} are barely "
                        "longer than pauses inside lines; listen to check the split."
                    )
            clips_out[clip] = [pp.process(t, radio_filter=args.radio) for t in takes]
        if not clips_out.get("confirmed") or not clips_out.get("repeat"):
            problems.append(f"{pack}: needs at least confirmed and repeat; skipped")
            continue
        if dest.exists():
            for old in dest.glob("*.wav"):
                old.unlink()
        for clip, audios in clips_out.items():
            for i, audio in enumerate(audios, 1):
                name = f"{clip}.wav" if i == 1 else f"{clip}_{i}.wav"
                pp.write_wav(dest / name, audio)
                secs = audio.size / pp.RATE
                # "Unavailable" explains something, so it may run a little longer.
                limit = meta["max_s"] + (0.8 if clip == "unavailable" else 0)
                if secs > limit:
                    problems.append(f"{pack}/{name}: {secs:.1f} s (aim for {limit:.1f} s)")
                made += 1
        name = pack + (" (Radio)" if args.radio else "")
        (dest / "pack.json").write_text(
            json.dumps(
                {
                    "name": name,
                    "author": "Void Command",
                    "description": meta["description"],
                    "license": "Voices generated with ElevenLabs under the creator's plan.",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"{name}: {sum(len(v) for v in clips_out.values())} clips -> {dest}")
    print(f"{made} clips written.")
    for p in problems:
        print("  !", p)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scripts", help="write paste-ready text files")
    g = sub.add_parser("generate", help="make every line with the ElevenLabs API")
    g.add_argument("--pack", action="append", help="only this pack (repeatable)")
    g.add_argument("--force", action="store_true", help="redo lines that already exist")
    i = sub.add_parser("import", help="build voice packs from voice-lines/recordings")
    i.add_argument("--radio", action="store_true", help="add a light radio filter")
    i.add_argument("--recordings", help=f"read from here instead of {REC_DIR}")
    i.add_argument("--out", help=f"write packs here instead of {PACKS_DIR}")
    args = ap.parse_args()
    cmds = {
        "scripts": cmd_scripts,
        "generate": cmd_generate,
        "import": cmd_import,
    }
    cmds[args.cmd](args)


if __name__ == "__main__":
    main()
