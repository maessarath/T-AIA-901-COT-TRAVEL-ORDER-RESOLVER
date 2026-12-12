"""Étape 8 · Positions des villes (Aristofane).

Lit : ``normalized``.
Écrit : ``positions`` = {"<Ville>": {"lat", "lon"}} en degrés décimaux (WGS 84).
Erreurs : UNKNOWN_PLACE.

Implémentation de départ : lecture de data/cities_benin.csv (coordonnées approximatives à vérifier).
"""
from __future__ import annotations

from pipeline.contract import ErrorCode, Step, fail
from pipeline.referential import cities


def run(req: dict) -> dict:
    norm = req.get("normalized") or {}
    names = [norm.get("departure"), *norm.get("via", []), norm.get("destination")]
    table = cities()
    req["positions"] = {}
    for name in names:
        if name not in table:
            return fail(req, ErrorCode.UNKNOWN_PLACE, Step.POSITIONS, f"No position for '{name}'.", place=name)
        req["positions"][name] = {"lat": table[name]["lat"], "lon": table[name]["lon"]}
    return req
