"""Le score de confiance du Transformer est-il fiable ? Étalonnage et choix d'un seuil de confirmation.

    python -m pipeline.extraction.calibration [--sets test_generated test_unseen test_noisy test_fr]

Pour chaque lieu rendu (départ ou destination) : sa confiance (places.meta.spans[].confidence) et s'il est juste.
    - tableau d'étalonnage : par tranche de confiance, part de lieux justes (un modèle bien étalonné dit 0,9
      quand il a raison 9 fois sur 10) et erreur d'étalonnage moyenne (ECE) ;
    - seuil : la plus petite confiance telle que les lieux au-dessus sont justes à 99 %. Sous ce seuil,
      l'orchestrateur peut demander confirmation (« Vous partez bien de … ? »).
Résultat : docs/extraction/results/calibration.json.
"""
from __future__ import annotations

import argparse
import json
import sys

from .dataset import gold_slots, read_jsonl
from .evaluate import DATA_DIR, RESULTS_DIR
from .module import load_extractor
from .text_utils import fold

BINS = [0.0, 0.5, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0001]


def collect(extractor, sets: list[str]) -> list[tuple[float, bool]]:
    points = []
    for name in sets:
        path = DATA_DIR / f"{name}.jsonl"
        if not path.is_file():
            continue
        for rec in read_jsonl(path):
            gold = rec.get("gold") or gold_slots(rec["entities"])
            pred = extractor.extract(rec["text"])
            conf = {s["text"]: s.get("confidence") for s in pred.get("spans", [])}
            for slot in ("departure", "destination"):
                if pred[slot] and conf.get(pred[slot]) is not None:
                    ok = bool(gold[slot]) and fold(pred[slot]) == fold(gold[slot])
                    points.append((conf[pred[slot]], ok))
    return points


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--backend", default="transformer")
    parser.add_argument("--sets", nargs="+", default=["test_generated", "test_unseen", "test_noisy", "test_fr"])
    parser.add_argument("--target", type=float, default=0.99)
    args = parser.parse_args()
    points = collect(load_extractor(args.backend), args.sets)
    table, ece = [], 0.0
    for lo, hi in zip(BINS, BINS[1:]):
        b = [(c, ok) for c, ok in points if lo <= c < hi]
        if b:
            acc, mean_c = sum(ok for _, ok in b) / len(b), sum(c for c, _ in b) / len(b)
            ece += len(b) / len(points) * abs(acc - mean_c)
            table.append({"bin": f"[{lo:.2f} ; {min(hi, 1):.2f}[", "n": len(b), "confidence": round(mean_c, 3),
                          "accuracy": round(acc, 3)})
    threshold = None
    for t in sorted({round(c, 3) for c, _ in points}):
        above = [ok for c, ok in points if c >= t]
        if above and sum(above) / len(above) >= args.target:
            threshold = t
            break
    below = sum(1 for c, _ in points if threshold is not None and c < threshold)
    report = {"backend": args.backend, "places": len(points), "ece": round(ece, 4), "bins": table,
              "target_precision": args.target, "threshold": threshold,
              "share_to_confirm": round(below / len(points), 4) if points else None}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "calibration.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("| Confiance | n | confiance moyenne | part juste |\n|---|---|---|---|")
    for row in table:
        print(f"| {row['bin']} | {row['n']} | {row['confidence']} | {row['accuracy']} |")
    print(f"\nECE = {report['ece']} ; seuil pour {args.target:.0%} de lieux justes : {threshold} "
          f"({100 * (report['share_to_confirm'] or 0):.1f} % des lieux à confirmer)")


if __name__ == "__main__":
    main()
