"""Étape 2 · Détection de la langue (Franck).

Lit : ``input`` (audio_path ou text).
Écrit : ``language`` = {"code", "name", "score", "supported", "method"}.
Erreurs : UNSUPPORTED_LANG, LANG_UNCERTAIN.

Implémentation provisoire (``method = "stub"``) : simple repérage de mots courants pour le texte,
fongbe par défaut. À remplacer par MMS-LID (audio) et GlotLID (texte) après le banc d'essai.
"""
from __future__ import annotations

import re

from pipeline.contract import (DETECTED_LANGS, LANG_CONFIDENCE_THRESHOLD, SUPPORTED_LANGS, ErrorCode,
                               Step, fail)

_MARKERS = {
    "fra": {"je", "de", "à", "a", "aller", "vers", "depuis", "voudrais", "veux", "pour", "le", "la", "un",
            "comment", "me", "rendre", "en", "partant", "train", "billet", "quel", "il"},
    "eng": {"i", "to", "from", "go", "want", "how", "the", "get", "can", "would", "like", "a", "is",
            "what", "train", "ticket", "travel"},
}


def run(req: dict) -> dict:
    block = req.get("language")
    if block and block.get("method") == "user":
        return req  # langue choisie par l'utilisateur après un LANG_UNCERTAIN
    block = _detect(req.get("input") or {})
    req["language"] = block
    if block["score"] < LANG_CONFIDENCE_THRESHOLD:
        return fail(req, ErrorCode.LANG_UNCERTAIN, Step.LANGUAGE,
                    f"Language confidence {block['score']:.2f} below threshold.")
    if not block["supported"]:
        return fail(req, ErrorCode.UNSUPPORTED_LANG, Step.LANGUAGE,
                    f"Detected language {block['code']} is not supported.", lang=block["code"])
    return req


def make_block(code: str, score: float, method: str) -> dict:
    return {"code": code, "name": DETECTED_LANGS.get(code, code), "score": round(score, 2),
            "supported": code in SUPPORTED_LANGS, "method": method}


def _detect(inp: dict) -> dict:
    if inp.get("type") == "text":
        words = re.findall(r"[\wÀ-ÿ']+", (inp.get("text") or "").lower())
        counts = {lang: sum(w in markers for w in words) for lang, markers in _MARKERS.items()}
        best = max(counts, key=counts.get)
        if counts[best] >= 2 and counts[best] > min(counts.values()):
            return make_block(best, 0.9, "stub")
        return make_block("fon", 0.75, "stub")
    # TODO(Franck) : MMS-LID sur l'audio (facebook/mms-lid-256 ou autre, à choisir au banc d'essai).
    return make_block("fon", 0.75, "stub")
