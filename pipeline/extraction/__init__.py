"""Étape 6 · Départ et destination (Mériadeck).

Lit : ``translation_en.text``.
Écrit : ``places`` = {"departure", "destination", "via"} (noms tels qu'ils apparaissent dans la phrase).
Erreurs : MISSING_PLACE.

MODULE FACTICE : repère le mot qui suit une préposition (from/de/depuis, to/à/vers…).
À remplacer par le modèle de reconnaissance d'entités retenu.
"""
from __future__ import annotations

import re

from pipeline.contract import ErrorCode, Step, fail
from pipeline.referential import official_name

_NAME = r"([A-Za-zÀ-ÿ][\wÀ-ÿ'’]*(?:[- ][A-Z][\wÀ-ÿ'’]*)*)"
_DEPARTURE = re.compile(r"\b(?i:from|de|d'|d’|depuis|partant de|du)\s+" + _NAME)
_DESTINATION = re.compile(r"\b(?i:to|à|a|vers|pour|jusqu'à)\s+" + _NAME)


def run(req: dict) -> dict:
    text = (req.get("translation_en") or {}).get("text", "")
    # TODO(Mériadeck) : remplacer par le modèle d'extraction.
    departure = _first_place(_DEPARTURE, text)
    destination = _first_place(_DESTINATION, text, exclude=departure)
    req["places"] = {"departure": departure, "destination": destination, "via": [], "meta": {"stub": True}}
    if not departure or not destination:
        return fail(req, ErrorCode.MISSING_PLACE, Step.EXTRACTION, "Departure or destination missing.")
    return req


def _first_place(pattern: re.Pattern, text: str, exclude: str | None = None) -> str | None:
    for match in pattern.finditer(text):
        candidate = match.group(1).strip(" ?.!,")
        if candidate == exclude:
            continue
        # Un nom de ville connu, ou un mot qui commence par une majuscule (ville inconnue possible).
        if official_name(candidate) or candidate[:1].isupper():
            return candidate
    return None
