"""Étapes 4 et 11 · Traduction (David).

Étape 4 — to_english
    Lit : ``transcription.text``, ``language.code``.  Écrit : ``translation_en`` = {"text", "skipped"}.
Étape 11 — to_user_language
    Lit : ``answer.text_en``, ``language.code``.  Écrit : ``answer.text``, ``answer.lang``.
Erreurs : INTERNAL_ERROR.

MODULE FACTICE : recopie le texte sans le traduire. À remplacer par NLLB-200
(fon_Latn, fra_Latn <-> eng_Latn) ou le modèle retenu.
"""
from __future__ import annotations

from pipeline.contract import lang_code, source_text


def to_english(req: dict) -> dict:
    text = source_text(req)
    if lang_code(req) == "eng":
        req["translation_en"] = {"text": text, "skipped": True}
        return req
    # TODO(David) : traduire text depuis lang_code(req) vers l'anglais.
    req["translation_en"] = {"text": text, "skipped": False, "meta": {"stub": True}}
    return req


def to_user_language(req: dict) -> dict:
    answer = req.setdefault("answer", {})
    lang = lang_code(req) or "eng"
    answer["lang"] = lang
    if lang == "eng":
        answer["text"] = answer["text_en"]
        answer["skipped"] = True
        return req
    # TODO(David) : traduire answer["text_en"] vers lang.
    answer["text"] = answer["text_en"]
    answer["meta"] = {"stub": True}
    return req


run = to_english
