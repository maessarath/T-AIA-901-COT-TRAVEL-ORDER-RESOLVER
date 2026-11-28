"""Référentiel des villes du Bénin, partagé par la normalisation (7), les positions (8) et le graphe (9).

Fichiers :
    data/cities_benin.csv  name,aliases,lat,lon      (aliases séparés par « | »)
    data/edges_benin.csv   from,to,distance_km
"""
from __future__ import annotations

import csv
import unicodedata
from functools import lru_cache

from pipeline.contract import DATA_DIR

CITIES_FILE = DATA_DIR / "cities_benin.csv"
EDGES_FILE = DATA_DIR / "edges_benin.csv"


def key(name: str) -> str:
    """Forme de comparaison : minuscules, sans accents, tirets et apostrophes remplacés par des espaces."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().replace("-", " ").replace("'", " ").replace("’", " ")
    return " ".join(text.split())


@lru_cache(maxsize=1)
def cities() -> dict[str, dict]:
    """Nom officiel -> {"lat", "lon", "aliases"}."""
    result = {}
    with CITIES_FILE.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            aliases = [a for a in (row.get("aliases") or "").split("|") if a]
            result[row["name"]] = {"lat": float(row["lat"]), "lon": float(row["lon"]), "aliases": aliases}
    return result


@lru_cache(maxsize=1)
def lookup() -> dict[str, str]:
    """Forme de comparaison -> nom officiel (noms et alias)."""
    table = {}
    for name, info in cities().items():
        table[key(name)] = name
        for alias in info["aliases"]:
            table[key(alias)] = name
    return table


def official_name(raw: str) -> str | None:
    return lookup().get(key(raw))


def edges() -> list[tuple[str, str, float]]:
    with EDGES_FILE.open(encoding="utf-8") as f:
        return [(r["from"], r["to"], float(r["distance_km"])) for r in csv.DictReader(f)]
