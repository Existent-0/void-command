"""Voices you make yourself: your own recordings for each moment Void Command speaks.

A custom voice is an ordinary voice pack in the user voices folder, marked with
"custom": true in pack.json. Sounds can be WAV, MP3, OGG or FLAC; each is converted
to the 48 kHz 16-bit WAV the player uses, so any recording works. What each line says
goes in pack.json's "captions", the same as the voices that come with the app.
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from dudecmd.feedback.packs import (
    ABORTED,
    CONFIRMED,
    REPEAT,
    UNAVAILABLE,
    VoicePack,
    user_voices_dir,
)

RATE = 48000
AUDIO_TYPES = ("*.wav", "*.mp3", "*.ogg", "*.flac")  # what feedback.audiofile reads
MAX_SECONDS = 8.0  # longer clips are cut: a reply should be short
NAME_MAX = 40


@dataclass(frozen=True)
class Slot:
    key: str
    title: str
    text: str


SLOTS = (
    Slot(
        CONFIRMED,
        "Command Recognized",
        "Plays when Void Command understands you and runs the command. Something short "
        "like “Copy that” or “On it”.",
    ),
    Slot(
        REPEAT,
        "Didn't Catch That",
        "Plays when it couldn't make out what you said, so you know to say it again. "
        "Something like “Say again?”",
    ),
    Slot(
        UNAVAILABLE,
        "No Keybind",
        "Plays when it understood you, but that action has no keyboard or mouse bind in "
        "Star Citizen. Left empty, “Didn't Catch That” plays instead.",
    ),
    Slot(
        ABORTED,
        "Sequence Aborted",
        "Plays when you press your Abort key to stop a sequence.",
    ),
)


class VoiceError(Exception):
    pass


def is_custom(pack: VoicePack) -> bool:
    meta = pack.folder / "pack.json"
    try:
        return bool(json.loads(meta.read_text(encoding="utf-8")).get("custom"))
    except (OSError, ValueError):
        return False


def words_from_file(path: Path) -> str:
    """A first guess at what a sound says, from its file name: "copy_that.mp3" says
    "Copy that". Names like "confirmed_3" (a voice's own numbering) say nothing."""
    stem = Path(path).stem
    m = re.fullmatch(r"([a-z]+)(?:_\d+)?", stem.lower())
    if m and m.group(1) in {s.key for s in SLOTS}:
        return ""
    words = " ".join(re.sub(r"[_\-.]+", " ", stem).split())
    words = re.sub(r"(?:\s*\(\d+\)|\s+\d+)$", "", words)  # "copy that (2)", "copy that 2"
    return words[:1].upper() + words[1:]


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:40] or "voice"


def decode(path: Path) -> np.ndarray:
    """A WAV, MP3, OGG or FLAC file as 48 kHz 16-bit samples, mono or stereo."""
    from dudecmd.feedback.audiofile import AudioFileError, read, resample, to_int16

    try:
        audio, rate = read(path, MAX_SECONDS)
    except AudioFileError as exc:
        raise VoiceError(
            f"Couldn't read {path.name}. Save it as MP3, WAV, OGG or FLAC and try again."
        ) from exc
    if not len(audio):
        raise VoiceError(f"{path.name} is empty.")
    audio = audio[:, :2]  # stereo at most
    data = to_int16(resample(audio, rate, RATE))
    return data if data.shape[1] > 1 else data[:, 0]


def write_wav(path: Path, samples: np.ndarray) -> None:
    import wave

    channels = 1 if samples.ndim == 1 else samples.shape[1]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.astype("<i2").tobytes())


def save_voice(
    name: str,
    sounds: dict[str, list[Path]],
    *,
    replace: VoicePack | None = None,
    root: Path | None = None,
    captions: dict[str, list[str]] | None = None,
) -> Path:
    """Create a custom voice (or rebuild `replace`) from sound files per slot, with what
    each one says (`captions`, in the same order). Returns its folder. Every sound is
    converted first, so a bad file changes nothing."""
    name = " ".join(name.split())[:NAME_MAX]
    if not name:
        raise VoiceError("Give your voice a name.")
    if not any(sounds.get(s.key) for s in SLOTS):
        raise VoiceError("Add at least one sound.")
    root = root or user_voices_dir()
    root.mkdir(parents=True, exist_ok=True)
    converted: dict[str, list[np.ndarray]] = {
        key: [decode(Path(p)) for p in files] for key, files in sounds.items() if files
    }
    if replace is not None and replace.folder.parent == root:
        folder = replace.folder
    else:
        base, folder, n = slug(name), root / slug(name), 2
        while folder.exists():
            folder = root / f"{base}-{n}"
            n += 1
    tmp = folder.with_name(folder.name + ".saving")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir()
    said: dict[str, str] = {}
    for key, clips in converted.items():
        words = (captions or {}).get(key) or []
        for i, samples in enumerate(clips, 1):
            file = f"{key}.wav" if i == 1 else f"{key}_{i}.wav"
            write_wav(tmp / file, samples)
            text = " ".join(str(words[i - 1]).split()) if i <= len(words) else ""
            if text:
                said[file] = text
    meta = {"name": name, "author": "You", "description": "Your own recordings.", "custom": True}
    if said:
        meta["captions"] = said
    (tmp / "pack.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    if folder.exists():
        shutil.rmtree(folder)
    tmp.rename(folder)
    return folder


def delete_voice(pack: VoicePack) -> None:
    """Remove a custom voice's folder. Bundled voices can't be deleted."""
    if not is_custom(pack):
        raise VoiceError("Only voices you made can be deleted.")
    shutil.rmtree(pack.folder)
