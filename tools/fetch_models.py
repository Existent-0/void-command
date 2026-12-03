"""Download the Whisper speech models (CTranslate2 format) into models/.

    python tools/fetch_models.py               # tiny.en and base.en (what the installer ships)
    python tools/fetch_models.py small.en      # also the Accurate tier

Models come from Hugging Face (Systran/faster-whisper-<name>, MIT). They are never
committed to git.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    from faster_whisper.utils import download_model

    names = sys.argv[1:] or ["tiny.en", "base.en"]
    for name in names:
        out = ROOT / "models" / name
        if (out / "model.bin").is_file():
            print(f"{name}: already there")
            continue
        out.mkdir(parents=True, exist_ok=True)
        download_model(name, output_dir=str(out))
        print(f"{name}: downloaded to {out}")


if __name__ == "__main__":
    main()
