"""Étape 5 · Est-ce un trajet ? (Ruth).

Lit : ``translation_en.text``.
Écrit : ``intent`` = {"is_trip", "score"}.
Erreurs : NOT_TRIP.

MODULE FACTICE : repérage de mots-clés. À remplacer par le classifieur retenu.
Tant que la traduction est factice, le texte peut encore être en français : les mots-clés couvrent les deux.
"""
from __future__ import annotations

import re

from pipeline.contract import ErrorCode, Step, fail

_TRIP_WORDS = {
    "go", "get", "travel", "trip", "route", "from", "train", "bus", "ticket", "leave", "reach",
    "aller", "rendre", "voyage", "trajet", "depuis", "vers", "partant", "billet", "rejoindre", "itinéraire",
}


def run(req: dict) -> dict:
    text = (req.get("translation_en") or {}).get("text", "")
    words = set(re.findall(r"[\wÀ-ÿ']+", text.lower()))
    hits = len(words & _TRIP_WORDS)
    # TODO(Ruth) : remplacer par le modèle de classification.
    is_trip = hits >= 1
    req["intent"] = {"is_trip": is_trip, "score": 0.9 if is_trip else 0.8, "meta": {"stub": True}}
    if not is_trip:
        return fail(req, ErrorCode.NOT_TRIP, Step.INTENT, "No trip request detected.")
    return req
