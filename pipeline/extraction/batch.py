"""Évaluation isolée de l'étape 6 au format du sujet T-AIA-901.

    python -m pipeline.extraction.batch < phrases.txt > resultats.txt
    python -m pipeline.extraction.batch phrases.txt --backend transformer

Entrée (UTF-8) : une ligne « sentenceID,sentence » par phrase. La phrase peut contenir des virgules :
seule la première virgule sépare l'identifiant.
Sortie (UTF-8) : « sentenceID,Departure,Destination », ou « sentenceID,UNKNOWN » quand le départ ou
la destination manque (aucun couple n'est alors rendu). Avec --normalize, les lieux sont écrits sous leur
nom officiel (référentiel data/) ou, à défaut, avec une majuscule à chaque mot.

Les codes NOT_FRENCH et NOT_TRIP du sujet relèvent des étapes 2 et 5 : ils sont produits par le
pipeline complet, pas par cette étape seule. Les lieux sont rendus tels qu'écrits dans la phrase.
"""
from __future__ import annotations

import argparse
import re
import sys

from .module import load_extractor


def display_name(raw: str) -> str:
    """Nom officiel du référentiel s'il existe, sinon majuscule à chaque mot (« port boulet » → « Port Boulet »)."""
    try:
        from pipeline.referential import official_name
        official = official_name(raw)
    except Exception:  # référentiel absent : on garde la mise en forme simple
        official = None
    return official or re.sub(r"[^\W\d_]+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), raw.strip())


def resolve_line(extractor, line: str, normalize: bool = False) -> str | None:
    line = line.strip().lstrip("﻿")
    if not line:
        return None
    sid, _, sentence = line.partition(",")
    result = extractor.extract(sentence.strip()) if sentence.strip() else {"departure": None, "destination": None}
    if result["departure"] and result["destination"]:
        dep, arr = result["departure"], result["destination"]
        if normalize:
            dep, arr = display_name(dep), display_name(arr)
        return f"{sid},{dep},{arr}"
    return f"{sid},UNKNOWN"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", nargs="?", help="fichier d'entrée (sinon l'entrée standard)")
    parser.add_argument("--backend", default="rules", help="rules, spacy ou transformer")
    parser.add_argument("--normalize", action="store_true",
                        help="nom officiel du référentiel, sinon majuscules (« kotonou » → Cotonou, « tours » → Tours)")
    args = parser.parse_args()
    extractor = load_extractor(args.backend)
    if args.file:
        stream = open(args.file, encoding="utf-8-sig")
    else:
        sys.stdin.reconfigure(encoding="utf-8")
        stream = sys.stdin
    for line in stream:
        out = resolve_line(extractor, line, args.normalize)
        if out is not None:
            print(out, flush=True)


if __name__ == "__main__":
    main()
