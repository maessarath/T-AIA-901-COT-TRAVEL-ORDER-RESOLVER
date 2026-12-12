"""Étape 7 · Normalisation des noms (Haryis).

Lit : ``places``.
Écrit : ``normalized`` = {"departure", "destination", "via"} sous la forme officielle du référentiel.
Erreurs : UNKNOWN_PLACE.

Implémentation de départ : comparaison sans accents, majuscules ni tirets, plus les alias
de data/cities_benin.csv. À enrichir (fautes de frappe, distance d'édition…).
"""
from __future__ import annotations

from pipeline.contract import ErrorCode, Step, fail
from pipeline.referential import official_name


def run(req: dict) -> dict:
    places = req.get("places") or {}
    departure = official_name(places.get("departure") or "")
    destination = official_name(places.get("destination") or "")
    via = [official_name(v) for v in places.get("via", [])]
    req["normalized"] = {"departure": departure, "destination": destination, "via": via}
    for raw, found in [(places.get("departure"), departure), (places.get("destination"), destination),
                       *zip(places.get("via", []), via)]:
        if found is None:
            return fail(req, ErrorCode.UNKNOWN_PLACE, Step.NORMALIZATION,
                        f"Place '{raw}' not found in Benin referential.", place=raw)
    return req
