"""Write each voiced pack's line texts into its pack.json as "captions" (file -> words),
from voice-lines/lines.csv. Captions show on the overlay (Settings › Accessibility).

    python tools/add_captions.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    lines: dict[str, dict[str, str]] = {}
    with open(ROOT / "voice-lines" / "lines.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            n = int(r["n"])
            name = f"{r['clip']}.wav" if n == 1 else f"{r['clip']}_{n}.wav"
            lines.setdefault(r["pack"].lower(), {})[name] = r["text"].strip()
    for folder in sorted((ROOT / "assets" / "voices").iterdir()):
        caps = lines.get(folder.name.lower())
        meta_path = folder / "pack.json"
        if not caps or not meta_path.is_file():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        have = {p.name.lower() for p in folder.glob("*.wav")}
        meta["captions"] = {k: v for k, v in sorted(caps.items()) if k in have}
        meta_path.write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"{folder.name}: {len(meta['captions'])} captions")


if __name__ == "__main__":
    main()
