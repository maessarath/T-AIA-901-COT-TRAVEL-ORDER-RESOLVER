"""python -m pipeline.geodata build [--pbf CHEMIN]"""
import argparse
import sys
from pathlib import Path

from pipeline.geodata import PBF_FILE

parser = argparse.ArgumentParser(prog="python -m pipeline.geodata")
parser.add_argument("command", choices=["build"])
parser.add_argument("--pbf", type=Path, default=PBF_FILE, help="carte OSM (.osm.pbf)")
args = parser.parse_args()

if not args.pbf.exists():
    sys.exit(f"Carte introuvable : {args.pbf}\nLancer d'abord : python tools/osm_download.py")

from pipeline.geodata.extract import build  # noqa: E402  (osmium seulement pour la construction)

count = build(pbf=args.pbf)
print(f"{count} localités écrites dans data/places_benin.csv")
