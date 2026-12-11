"""Télécharge la carte OSM du Bénin (Geofabrik) et vérifie son empreinte MD5.

    python tools/osm_download.py [--out DOSSIER]

Ensuite : python -m pipeline.geodata build
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://download.geofabrik.de/africa/benin-latest.osm.pbf"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "osm"
USER_AGENT = "travel-order-resolver/0.1"


def fetch(url: str) -> urllib.request.addinfourl:
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=60)


def download(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / URL.rsplit("/", 1)[1]
    part = target.with_suffix(target.suffix + ".part")

    with fetch(URL + ".md5") as resp:
        expected = resp.read().decode().split()[0]

    digest = hashlib.md5()
    size = 0
    with fetch(URL) as resp, part.open("wb") as f:
        for chunk in iter(lambda: resp.read(1 << 20), b""):
            f.write(chunk)
            digest.update(chunk)
            size += len(chunk)

    if digest.hexdigest() != expected:
        part.unlink()
        sys.exit(f"Empreinte MD5 différente ({digest.hexdigest()} au lieu de {expected}) : fichier supprimé.")
    part.replace(target)
    print(f"{target} : {size / 1e6:.1f} Mo, MD5 OK")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="dossier de destination")
    download(parser.parse_args().out)
