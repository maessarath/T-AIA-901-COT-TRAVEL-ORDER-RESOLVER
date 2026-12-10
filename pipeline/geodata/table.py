"""Format de la table des localités tirée de la carte OSM du Bénin.

Une ligne par nœud OSM portant un tag ``place`` retenu et un ``name``.
"""
from __future__ import annotations

import csv
from pathlib import Path

# L'ordre est le rang de départage des homonymes (index 0 = prioritaire).
PLACE_TYPES: tuple[str, ...] = ("city", "town", "village", "suburb", "quarter", "hamlet", "neighbourhood")
COLUMNS = ["name", "name_fr", "alt_names", "place", "lat", "lon", "osm_id"]
ALT_NAME_TAGS = ("alt_name", "old_name", "official_name")


def _alt_names(name: str, tags: dict[str, str]) -> str:
    seen: list[str] = []
    for tag in ALT_NAME_TAGS:
        for alt in (tags.get(tag) or "").split(";"):
            alt = alt.strip()
            if alt and alt != name and alt not in seen:
                seen.append(alt)
    return "|".join(seen)


def place_row(osm_id: int, tags: dict[str, str], lat: float, lon: float) -> dict | None:
    """Ligne de la table pour un nœud OSM, ou None s'il n'est pas une localité retenue."""
    name = (tags.get("name") or "").strip()
    place = tags.get("place")
    if not name or place not in PLACE_TYPES:
        return None
    return {
        "name": name,
        "name_fr": (tags.get("name:fr") or "").strip(),
        "alt_names": _alt_names(name, tags),
        "place": place,
        "lat": round(lat, 6),
        "lon": round(lon, 6),
        "osm_id": int(osm_id),
    }


def write_places(rows: list[dict], path: Path) -> None:
    """Écrit la table triée par (name, osm_id), pour que deux extractions identiques donnent le même fichier."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in sorted(rows, key=lambda r: (r["name"], r["osm_id"])):
            writer.writerow({k: ("" if row.get(k) is None else row[k]) for k in COLUMNS})


def read_places(path: Path) -> dict[str, list[dict]]:
    """Nom -> liste des localités portant ce nom (homonymes)."""
    table: dict[str, list[dict]] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            row["lat"] = float(row["lat"])
            row["lon"] = float(row["lon"])
            row["osm_id"] = int(row["osm_id"])
            table.setdefault(row["name"], []).append(row)
    return table
