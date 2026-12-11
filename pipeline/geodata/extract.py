"""Construction de la table des localités à partir de la carte OSM (pyosmium).

    python -m pipeline.geodata build [--pbf CHEMIN]
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import osmium

from pipeline.geodata import META_FILE, PBF_FILE, PLACES_FILE
from pipeline.geodata.table import place_row, write_places

SOURCE_URL = "https://download.geofabrik.de/africa/benin-latest.osm.pbf"


def extract_places(pbf: Path) -> list[dict]:
    """Localités retenues parmi les nœuds de la carte."""
    rows = []
    for node in osmium.FileProcessor(str(pbf), osmium.osm.NODE):
        if "place" not in node.tags or not node.location.valid():
            continue
        tags = {tag.k: tag.v for tag in node.tags}
        row = place_row(node.id, tags, node.location.lat, node.location.lon)
        if row:
            rows.append(row)
    return rows


def map_date(pbf: Path) -> str:
    """Date de la carte (en-tête OSM), sinon date de modification du fichier, au format AAAA-MM-JJ."""
    stamp = osmium.FileProcessor(str(pbf)).header.get("osmosis_replication_timestamp")
    if stamp:
        return stamp[:10]
    return datetime.fromtimestamp(pbf.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d")


def _md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(pbf: Path = PBF_FILE, out: Path = PLACES_FILE, meta: Path = META_FILE) -> int:
    """Écrit la table et ses métadonnées ; renvoie le nombre de localités."""
    rows = extract_places(pbf)
    write_places(rows, out)
    info = {"source": SOURCE_URL, "map_date": map_date(pbf), "md5": _md5(pbf), "count": len(rows)}
    meta.write_text(json.dumps(info, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(rows)
