"""La chaîne réelle : extraction (étape 6) puis normalisation (étape 7, Haryis). Le nom officiel est-il le bon ?

    python -m pipeline.extraction.chain --backends rules transformer [--sets test_generated test_real_fr]

Référence : la normalisation appliquée aux lieux **attendus** (ce qu'aurait donné une extraction parfaite).
Pour chaque phrase dont les deux lieux attendus sont reconnus par la normalisation :
    juste   la normalisation des lieux extraits donne les mêmes noms officiels ;
    perdu   l'extraction a raté ou déformé un lieu, et la normalisation ne le retrouve pas (UNKNOWN_PLACE) ;
    faux    la normalisation renvoie un autre lieu officiel que l'attendu (le cas le plus grave : un mauvais trajet).
Nécessite pipeline.normalization avec son référentiel (branche feat/normalization).
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

from .dataset import gold_slots, read_jsonl
from .evaluate import DATA_DIR, RESULTS_DIR, SETS
from .module import load_extractor


def _normalize(norm_run, dep, arr) -> tuple:
    req = {"status": "running", "error": None, "places": {"departure": dep, "destination": arr, "via": []}}
    out = norm_run(copy.deepcopy(req))
    n = out.get("normalized") or {}
    return n.get("departure"), n.get("destination")


def chain(extractor, records: list[dict], norm_run) -> dict:
    counts = {"evaluable": 0, "correct": 0, "lost": 0, "wrong": 0}
    wrong_examples = []
    for rec in records:
        gold = rec.get("gold") or gold_slots(rec["entities"])
        if not (gold["departure"] and gold["destination"]):
            continue
        ref = _normalize(norm_run, gold["departure"], gold["destination"])
        if not (ref[0] and ref[1]):
            continue  # la normalisation ne reconnaît pas les lieux attendus (ville étrangère, quartier…)
        counts["evaluable"] += 1
        if getattr(extractor, "uses_source", False):  # double lecture : aussi la phrase d'origine
            pred = extractor.extract(rec["text"], source=rec.get("source_text"))
        else:
            pred = extractor.extract(rec["text"])
        got = _normalize(norm_run, pred["departure"], pred["destination"]) if pred["departure"] and pred["destination"] \
            else (None, None)
        if got == ref:
            counts["correct"] += 1
        elif None in got:
            counts["lost"] += 1
        else:
            counts["wrong"] += 1
            wrong_examples.append({"text": rec["text"], "expected": ref, "got": got})
    n = counts["evaluable"] or 1
    return {**counts, "correct_rate": round(counts["correct"] / n, 4), "wrong_rate": round(counts["wrong"] / n, 4),
            "wrong_examples": wrong_examples[:10]}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--backends", nargs="+", default=["rules"])
    parser.add_argument("--sets", nargs="+", default=SETS)
    args = parser.parse_args()
    try:
        from pipeline.normalization import run as norm_run
        from pipeline.normalization import matcher  # noqa: F401  (présent seulement avec la vraie normalisation)
    except ImportError as exc:
        sys.exit(f"Normalisation réelle introuvable ({exc}) : fusionner feat/normalization d'abord.")
    report = {}
    print("| Modèle | Jeu | phrases évaluables | nom officiel juste | lieu perdu | **mauvais lieu** |")
    print("|---|---|---|---|---|---|")
    for backend in args.backends:
        extractor = load_extractor(backend)
        for name in args.sets:
            path = DATA_DIR / f"{name}.jsonl"
            if not path.is_file():
                continue
            r = chain(extractor, read_jsonl(path), norm_run)
            report[f"{backend}/{name}"] = r
            print(f"| {backend} | {name} | {r['evaluable']} | {100 * r['correct_rate']:.1f} % | {r['lost']} | {r['wrong']} |",
                  flush=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "chain.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
