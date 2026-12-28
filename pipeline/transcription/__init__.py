"""Étape 3 · Transcription (Dara).

Lit : ``input.audio_path``, ``language.code``.
Écrit : ``transcription`` = {"text", "skipped", "meta"}. Aucune autre étape ne doit dépendre de ``meta``.
Erreurs : ASR_EMPTY (aucune parole, ou rien de compris).

Fon et français, même mélangés : un seul modèle (``engine.py``), quelle que soit la langue annoncée par l'étape 2.
Anglais : Whisper d'origine (décision D9), si ``faster-whisper`` est installé.
Le modèle est chargé au premier audio, puis gardé en mémoire. ``preload()`` permet de le charger au lancement.
Pour une entrée texte, l'orchestrateur n'appelle pas ce module : il recopie input.text (skipped = true).

Réglages par variables d'environnement : ``STT_MODEL_DIR`` (dossier du modèle), ``STT_THREADS`` (4 par défaut).
"""
from __future__ import annotations

import os
import time
from functools import lru_cache
from pathlib import Path

from pipeline.contract import ROOT, ErrorCode, Step, fail

MODEL_DIR = ROOT / "models" / "stt_fonfr"


@lru_cache(maxsize=1)
def _cities() -> list[list[str]]:
    from pipeline.referential import cities
    return [[name, *info["aliases"]] for name, info in cities().items()]


@lru_cache(maxsize=1)
def _forms() -> dict:
    from pipeline.transcription.postprocess import city_forms
    return city_forms(_cities())


@lru_cache(maxsize=1)
def _engine():
    from pipeline.transcription.engine import SpeechToText
    folder = Path(os.environ.get("STT_MODEL_DIR", MODEL_DIR))
    if not (folder / "model_int8.onnx").is_file():
        raise FileNotFoundError(f"Speech model missing in {folder}. See pipeline/transcription/README.md.")
    return SpeechToText(folder, _cities(), threads=int(os.environ.get("STT_THREADS", 4)))


@lru_cache(maxsize=1)
def _english():
    from faster_whisper import WhisperModel
    return WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=int(os.environ.get("STT_THREADS", 4)))


def preload() -> None:
    """Charge le modèle fon + français et fait un premier calcul, pour que la première demande ne paie pas l'attente."""
    import numpy as np
    from pipeline.transcription import vad
    vad.has_speech(np.zeros(16_000, dtype=np.float32))
    _engine()(np.zeros(16_000, dtype=np.float32))


def run(req: dict) -> dict:
    from pipeline.transcription import vad
    from pipeline.transcription.engine import SAMPLE_RATE, read_wav
    from pipeline.transcription.postprocess import finish

    start = time.perf_counter()
    audio = read_wav(req["input"]["audio_path"])
    pieces = vad.speech_segments(audio)
    seconds = {"vad": time.perf_counter() - start}
    english = (req.get("language") or {}).get("code") == "eng"
    meta = {"engine": "whisper-small" if english else "ctc-fon-fra", "segments": []}
    req["transcription"] = {"text": "", "skipped": False, "meta": meta}

    if pieces and english:
        t0 = time.perf_counter()
        parts, _ = _english().transcribe(audio, language="en", condition_on_previous_text=False, vad_filter=True)
        texts = [p.text for p in parts]
        seconds["whisper"] = time.perf_counter() - t0
    else:
        texts = []
        for a, b in pieces:
            result = _engine()(audio[a:b])
            for name, value in result.seconds.items():
                seconds[name] = seconds.get(name, 0.0) + value
            meta["segments"].append({"start": round(a / SAMPLE_RATE, 2), "end": round(b / SAMPLE_RATE, 2),
                                     "heard": result.heard, "cities_from_sound": result.cities})
            texts.append(result.text)

    text = finish(" ".join(t.strip() for t in texts if t.strip()), {} if english else _forms())
    req["transcription"]["text"] = text
    meta["ms"] = {name: round(1000 * value) for name, value in seconds.items()}
    if not any(c.isalpha() for c in text):
        req["transcription"]["text"] = ""
        reason = "No speech in the recording." if not pieces else "Speech detected, but nothing was understood."
        return fail(req, ErrorCode.ASR_EMPTY, Step.TRANSCRIPTION, reason)
    return req


def copy_text_input(req: dict) -> dict:
    """Entrée texte : pas de transcription, on recopie le texte saisi."""
    req["transcription"] = {"text": req["input"]["text"], "skipped": True}
    return req
