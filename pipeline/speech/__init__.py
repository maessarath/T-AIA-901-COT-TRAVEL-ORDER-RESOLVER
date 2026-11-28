"""Étape 12 · Synthèse vocale (Bienvenue).

Lit : ``answer.text``, ``answer.lang``.
Écrit : ``speech`` = {"audio_path", "lang"} (fichier WAV dans data/out/).
Erreurs : INTERNAL_ERROR.

MODULE FACTICE : écrit une demi-seconde de silence. À remplacer par MMS-TTS
(facebook/mms-tts-fon, -fra, -eng) ou le modèle retenu.
"""
from __future__ import annotations

import wave

from pipeline.contract import OUT_DIR, SAMPLE_RATE


def run(req: dict) -> dict:
    answer = req.get("answer") or {}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{req['id']}.wav"
    # TODO(Bienvenue) : synthétiser answer["text"] dans la langue answer["lang"].
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(b"\x00\x00" * (SAMPLE_RATE // 2))
    req["speech"] = {"audio_path": str(path), "lang": answer.get("lang"), "meta": {"stub": True}}
    return req
