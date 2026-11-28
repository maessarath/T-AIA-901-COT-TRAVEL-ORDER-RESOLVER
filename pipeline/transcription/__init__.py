"""Étape 3 · Transcription (Dara).

Lit : ``input.audio_path``, ``language.code``.
Écrit : ``transcription`` = {"text", "skipped"}.
Erreurs : ASR_EMPTY.

MODULE FACTICE : renvoie un texte fixe. À remplacer par MMS-1b-all (adaptateur de la langue détectée).
Pour une entrée texte, l'orchestrateur n'appelle pas ce module : il recopie input.text (skipped = true).
"""
from __future__ import annotations

from pipeline.contract import ErrorCode, Step, fail


def run(req: dict) -> dict:
    audio_path = (req.get("input") or {}).get("audio_path")
    # TODO(Dara) : transcrire audio_path avec le modèle choisi, adaptateur = req["language"]["code"].
    text = "[transcription factice]" if audio_path else ""
    req["transcription"] = {"text": text, "skipped": False, "meta": {"stub": True}}
    if not text.strip():
        return fail(req, ErrorCode.ASR_EMPTY, Step.TRANSCRIPTION, "Empty transcription.")
    return req


def copy_text_input(req: dict) -> dict:
    """Entrée texte : pas de transcription, on recopie le texte saisi."""
    req["transcription"] = {"text": req["input"]["text"], "skipped": True}
    return req
