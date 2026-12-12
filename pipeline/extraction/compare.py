"""Deux modèles sont-ils vraiment différents ? Test de McNemar sur les phrases justes, jeu par jeu.

    python -m pipeline.extraction.compare transformer rules [--sets test_generated test_fr ...]

Pour chaque jeu, on compte les phrases que seul A réussit (b) et celles que seul B réussit (c). Si les deux modèles
se valaient, b et c suivraient une loi binomiale de paramètre 1/2 : la p-valeur (test exact, bilatéral) dit à quel
point l'écart observé serait improbable sous cette hypothèse. p < 0,05 : écart significatif.
Lit les résultats déjà écrits par evaluate.py (docs/extraction/results/<modèle>_<jeu>.json).
"""
from __future__ import annotations

import argparse
import json
import sys
from math import comb
from pathlib import Path

from .dataset import read_jsonl
from .evaluate import DATA_DIR, RESULTS_DIR, SETS


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def compare(a: str, b: str, name: str, results_dir: Path = RESULTS_DIR, data_dir: Path = DATA_DIR) -> dict | None:
    fa, fb = results_dir / f"{a}_{name}.json", results_dir / f"{b}_{name}.json"
    if not (fa.is_file() and fb.is_file() and (data_dir / f"{name}.jsonl").is_file()):
        return None
    ids = [r["id"] for r in read_jsonl(data_dir / f"{name}.jsonl")]
    wrong_a = {e["id"] for e in json.loads(fa.read_text(encoding="utf-8"))["errors"]}
    wrong_b = {e["id"] for e in json.loads(fb.read_text(encoding="utf-8"))["errors"]}
    only_a = sum(1 for i in ids if i not in wrong_a and i in wrong_b)
    only_b = sum(1 for i in ids if i in wrong_a and i not in wrong_b)
    return {"set": name, "n": len(ids), "only_a": only_a, "only_b": only_b, "p_value": mcnemar_exact(only_a, only_b)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("a")
    parser.add_argument("b")
    parser.add_argument("--sets", nargs="+", default=SETS)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args()
    print(f"| Jeu | n | seul {args.a} juste | seul {args.b} juste | p (McNemar exact) | Verdict |")
    print("|---|---|---|---|---|---|")
    for name in args.sets:
        r = compare(args.a, args.b, name, args.results_dir, args.data_dir)
        if r:
            verdict = "écart significatif" if r["p_value"] < 0.05 else "pas de différence démontrée"
            print(f"| {name} | {r['n']} | {r['only_a']} | {r['only_b']} | {r['p_value']:.3g} | {verdict} |")


if __name__ == "__main__":
    main()
