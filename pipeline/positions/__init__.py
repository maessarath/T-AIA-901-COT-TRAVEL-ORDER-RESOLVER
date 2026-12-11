"""Étape 8 · Positions des villes (Aristofane).

Lit : ``normalized`` (noms officiels).
Écrit : ``positions`` = {"<Ville>": {"lat", "lon"}, ..., "meta": {...}} en degrés décimaux (WGS 84).
Erreurs : UNKNOWN_PLACE (nom absent de la table), INTERNAL_ERROR (table absente).

Source : data/places_benin.csv, extraite de la carte OSM du Bénin (pipeline/geodata).
Recherche exacte sur le nom officiel ; homonymes départagés par type de lieu
(city > town > village > suburb > quarter > hamlet > neighbourhood), puis plus petit osm_id.
"""
from __future__ import annotations

import pipeline.geodata as geodata
from pipeline.contract import ErrorCode, Step, fail
from pipeline.geodata.table import PLACE_TYPES


def pick(candidates: list[dict]) -> dict:
    """Localité retenue parmi les homonymes."""
    return min(candidates, key=lambda c: (PLACE_TYPES.index(c["place"]), c["osm_id"]))


def run(req: dict) -> dict:
    norm = req.get("normalized")
    if not isinstance(norm, dict):
        return fail(req, ErrorCode.UNKNOWN_PLACE, Step.POSITIONS, "No places to locate.")
    via = norm.get("via") or []
    if not isinstance(via, list):
        via = [via]
    names = [norm.get("departure"), *via, norm.get("destination")]
    for name in names:
        if not isinstance(name, str) or not name:
            return fail(req, ErrorCode.UNKNOWN_PLACE, Step.POSITIONS, f"No position for '{name}'.", place=name)
    names = list(dict.fromkeys(names))

    if not geodata.PLACES_FILE.exists():
        return fail(req, ErrorCode.INTERNAL_ERROR, Step.POSITIONS,
                    "Places table missing: run 'python -m pipeline.geodata build'.")
    try:
        table = geodata.places()
        map_date = geodata.places_meta().get("map_date")
    except (OSError, ValueError, KeyError) as exc:
        return fail(req, ErrorCode.INTERNAL_ERROR, Step.POSITIONS, f"Places table unreadable: {exc}.")

    positions: dict = {}
    picked: dict = {}
    req["positions"] = positions
    for name in names:
        candidates = table.get(name)
        if not candidates:
            return fail(req, ErrorCode.UNKNOWN_PLACE, Step.POSITIONS, f"No position for '{name}'.", place=name)
        best = pick(candidates)
        positions[name] = {"lat": best["lat"], "lon": best["lon"]}
        picked[name] = {"osm_id": best["osm_id"], "place": best["place"], "candidates": len(candidates)}

    positions["meta"] = {"source": "osm-geofabrik", "map_date": map_date,
                         "picked": picked}
    return req
