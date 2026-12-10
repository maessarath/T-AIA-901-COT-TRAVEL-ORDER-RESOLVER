"""Carte OSM du Bénin, partagée par l'équipe.

Fichiers :
    data/osm/benin-latest.osm.pbf   carte brute (téléchargée, hors git)
    data/places_benin.csv           localités extraites (versionnée, référence commune)
    data/places_benin.meta.json     source et date de la carte utilisée

Lecture seule ici : ce module n'importe pas osmium. La construction est dans ``extract.py``.
"""
from __future__ import annotations

import json
from functools import lru_cache

from pipeline.contract import DATA_DIR
from pipeline.geodata.table import read_places

PBF_FILE = DATA_DIR / "osm" / "benin-latest.osm.pbf"
PLACES_FILE = DATA_DIR / "places_benin.csv"
META_FILE = DATA_DIR / "places_benin.meta.json"


@lru_cache(maxsize=1)
def places() -> dict[str, list[dict]]:
    """Nom -> localités portant ce nom."""
    return read_places(PLACES_FILE)


@lru_cache(maxsize=1)
def places_meta() -> dict:
    if not META_FILE.exists():
        return {}
    return json.loads(META_FILE.read_text(encoding="utf-8"))
