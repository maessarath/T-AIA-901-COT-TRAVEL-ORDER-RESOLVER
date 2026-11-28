"""Étape 1 · Entrée (Franck).

Lit : le bloc ``input`` brut préparé par l'orchestrateur :
    {"type": "text", "source": "arg|stdin", "text": "..."}
    {"type": "audio", "source": "file", "file_path": "message.mp3"}
    {"type": "audio", "source": "mic", "max_seconds": 6}
Écrit : le bloc ``input`` complété (audio converti en WAV 16 kHz, mono, 16 bits).
Erreurs : EMPTY_INPUT, AUDIO_UNREADABLE.
"""
from __future__ import annotations

import array
import math
import shutil
import subprocess
import wave
from pathlib import Path

from pipeline.contract import (CHANNELS, SAMPLE_RATE, SAMPLE_WIDTH_BYTES, TMP_DIR, ErrorCode, Step,
                               fail)

# En dessous de ce niveau moyen (RMS sur 16 bits), l'enregistrement est considéré comme silencieux.
SILENCE_RMS = 200


def run(req: dict) -> dict:
    block = req.setdefault("input", {})
    kind = block.get("type")
    if kind == "text":
        return _text(req, block)
    if kind == "audio":
        if block.get("source") == "mic":
            return _mic(req, block)
        return _file(req, block)
    return fail(req, ErrorCode.EMPTY_INPUT, Step.INPUT, f"Unknown input type: {kind!r}")


def _text(req: dict, block: dict) -> dict:
    text = (block.get("text") or "").strip()
    block.update({"text": text, "audio_path": None})
    if not text:
        return fail(req, ErrorCode.EMPTY_INPUT, Step.INPUT, "Empty text input.")
    return req


def _file(req: dict, block: dict) -> dict:
    src = Path(block.get("file_path") or "")
    if not src.is_file():
        return fail(req, ErrorCode.AUDIO_UNREADABLE, Step.INPUT, f"File not found: {src}")
    if shutil.which("ffmpeg") is None:
        return fail(req, ErrorCode.INTERNAL_ERROR, Step.INPUT, "ffmpeg is not installed.")
    dst = _wav_path(req)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
           "-ac", str(CHANNELS), "-ar", str(SAMPLE_RATE), "-sample_fmt", "s16", str(dst)]
    if subprocess.run(cmd, capture_output=True).returncode != 0:
        return fail(req, ErrorCode.AUDIO_UNREADABLE, Step.INPUT, f"Cannot decode audio file: {src.name}")
    return _finish_audio(req, block, dst)


def _mic(req: dict, block: dict) -> dict:
    # TODO(Franck) : détection de fin de parole (silero-vad ou webrtcvad) au lieu d'une durée fixe.
    try:
        import sounddevice as sd
    except ImportError:
        return fail(req, ErrorCode.INTERNAL_ERROR, Step.INPUT,
                    "Microphone input needs the 'sounddevice' package (pip install sounddevice).")
    seconds = float(block.get("max_seconds", 6))
    frames = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=CHANNELS, dtype="int16")
    sd.wait()
    dst = _wav_path(req)
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(CHANNELS)
        w.setsampwidth(SAMPLE_WIDTH_BYTES)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(frames.tobytes())
    return _finish_audio(req, block, dst)


def _finish_audio(req: dict, block: dict, wav_path: Path) -> dict:
    with wave.open(str(wav_path), "rb") as w:
        n = w.getnframes()
        samples = array.array("h", w.readframes(n))
    duration = n / SAMPLE_RATE
    block.update({"audio_path": str(wav_path), "text": None, "duration_s": round(duration, 2)})
    rms = math.sqrt(sum(s * s for s in samples) / len(samples)) if samples else 0.0
    if duration < 0.3 or rms < SILENCE_RMS:
        return fail(req, ErrorCode.EMPTY_INPUT, Step.INPUT, "No speech detected in the recording.")
    return req


def _wav_path(req: dict) -> Path:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    return TMP_DIR / f"{req['id']}.wav"
