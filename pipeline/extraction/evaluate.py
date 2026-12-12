"""Évalue un extracteur sur les jeux de test (même mesure pour tous les modèles du benchmark).

    python -m pipeline.extraction.evaluate --backends rules spacy transformer [--table docs/extraction/benchmark.md]

Mesures, par « case » à remplir (départ, destination, étape) :
    précision = cases remplies juste / cases remplies
    rappel    = cases remplies juste / cases attendues
    F1        = moyenne harmonique des deux
plus l'exactitude par phrase (départ ET destination ET étapes justes)
et le temps moyen par phrase. La comparaison ignore majuscules, accents et tirets.

Résultats : docs/extraction/results/<backend>_<jeu>.json (+ la liste des erreurs).
"""
from __future__ import annotations

import argparse
import random
import sys
import json
import time
from pathlib import Path

from .dataset import gold_slots, read_jsonl
from .module import BACKENDS, load_extractor
from .text_utils import fold

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "extraction"
RESULTS_DIR = ROOT / "docs" / "extraction" / "results"


def _norm(value):
    return fold(value) if value else None


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4),
            "tp": tp, "fp": fp, "fn": fn}


def _bootstrap_ci(per_sentence: list[tuple[int, int, int, int]], n_boot: int = 1000, seed: int = 0) -> dict:
    """Intervalle de confiance à 95 % (rééchantillonnage des phrases) du F1 micro et de l'exactitude par phrase."""
    rng = random.Random(seed)
    n = len(per_sentence)
    f1s, accs = [], []
    for _ in range(n_boot):
        sample = [per_sentence[rng.randrange(n)] for _ in range(n)]
        tp, fp, fn, ok = (sum(x[i] for x in sample) for i in range(4))
        f1s.append(_prf(tp, fp, fn)["f1"])
        accs.append(ok / n)
    f1s.sort()
    accs.sort()
    lo, hi = int(0.025 * n_boot), int(0.975 * n_boot) - 1
    return {"f1": [round(f1s[lo], 4), round(f1s[hi], 4)], "sentence_accuracy": [round(accs[lo], 4), round(accs[hi], 4)]}


def evaluate(extractor, records: list[dict]) -> dict:
    counts = {k: [0, 0, 0] for k in ("departure", "destination", "via")}
    exact, errors, elapsed, swaps, invented = 0, [], 0.0, 0, 0
    per_sentence = []
    for rec in records:
        gold = rec.get("gold") or gold_slots(rec["entities"])
        t0 = time.perf_counter()
        if getattr(extractor, "uses_source", False):
            pred = extractor.extract(rec["text"], source=rec.get("source_text"))
        else:
            pred = extractor.extract(rec["text"])
        elapsed += time.perf_counter() - t0

        ok, before = True, [sum(counts[s][i] for s in ("departure", "destination")) for i in range(3)]
        for slot in ("departure", "destination"):
            g, p = _norm(gold[slot]), _norm(pred[slot])
            c = counts[slot]
            if p == g:
                c[0] += bool(p)  # case vide attendue et prédite vide : juste, sans compter
            else:
                ok = False
                if p:
                    c[1] += 1
                if g:
                    c[2] += 1
        g_via = [_norm(v) for v in gold["via"]]
        p_via = [_norm(v) for v in pred["via"]]
        hits = sum(1 for v in p_via if v in g_via)
        counts["via"][0] += hits
        counts["via"][1] += len(p_via) - hits
        counts["via"][2] += len(g_via) - hits
        ok = ok and g_via == p_via  # les étapes doivent être dans l'ordre du trajet
        g_dep, g_arr, p_dep, p_arr = (_norm(x) for x in (gold["departure"], gold["destination"],
                                                          pred["departure"], pred["destination"]))
        swaps += bool(p_dep and p_arr and p_dep == g_arr and p_arr == g_dep)
        invented += bool(not g_dep and not g_arr and (p_dep or p_arr))  # un couple pour une phrase sans lieu
        after = [sum(counts[s][i] for s in ("departure", "destination")) for i in range(3)]
        per_sentence.append((after[0] - before[0], after[1] - before[1], after[2] - before[2], int(ok)))
        if ok:
            exact += 1
        else:
            errors.append({"id": rec["id"], "text": rec["text"], "gold": gold,
                           "pred": {k: pred[k] for k in ("departure", "destination", "via")}})

    main = [sum(counts[s][i] for s in ("departure", "destination")) for i in range(3)]
    return {
        "backend": extractor.name,
        "n": len(records),
        "departure": _prf(*counts["departure"]),
        "destination": _prf(*counts["destination"]),
        "via": _prf(*counts["via"]),
        "micro_dep_arr": _prf(*main),
        "sentence_accuracy": round(exact / len(records), 4) if records else 0.0,
        "ci95": _bootstrap_ci(per_sentence) if records else None,
        "role_swaps": swaps,
        "places_invented_without_place": invented,
        "no_place_sentences": sum(1 for r in records if not (r.get("gold") or gold_slots(r["entities"]))["departure"]
                                  and not (r.get("gold") or gold_slots(r["entities"]))["destination"]),
        "ms_per_sentence": round(1000 * elapsed / len(records), 3) if records else 0.0,
        "errors": errors,
    }


SETS = ["test_generated", "test_unseen", "test_noisy", "test_fr", "test_manual", "test_hard", "test_real_fr",
        "test_translated"]


def _row(name: str, res: dict) -> str:
    v = res["via"]
    via = f"{v['f1']:.3f}" if v["tp"] + v["fp"] + v["fn"] else "—"  # aucun lieu d'étape attendu ni trouvé
    return (f"| {res['backend']} | {name} | {res['n']} | {res['departure']['f1']:.3f} | "
            f"{res['destination']['f1']:.3f} | {via} | {res['micro_dep_arr']['precision']:.3f} | "
            f"{res['micro_dep_arr']['recall']:.3f} | {res['micro_dep_arr']['f1']:.3f} | "
            f"{100 * res['sentence_accuracy']:.1f} % | [{res['ci95']['f1'][0]:.2f} ; {res['ci95']['f1'][1]:.2f}] | "
            f"{res['role_swaps']} | {res['ms_per_sentence']:.1f} |")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--backends", nargs="+", default=["rules"], help=f"parmi {', '.join(BACKENDS)}")
    parser.add_argument("--sets", nargs="+", default=SETS)
    parser.add_argument("--table", type=Path, help="écrit aussi le tableau Markdown dans ce fichier")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()

    args.results_dir.mkdir(parents=True, exist_ok=True)
    header = ("| Modèle | Jeu | n | F1 départ | F1 destination | F1 étape | Précision | Rappel | F1 micro "
              "| Phrases justes | IC 95 % F1 | Inversions | ms/phrase |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    rows = []
    for backend in args.backends:
        extractor = load_extractor(backend)  # pas de repli silencieux pendant une mesure
        for name in args.sets:
            if not (args.data_dir / f"{name}.jsonl").is_file():
                continue
            res = evaluate(extractor, read_jsonl(args.data_dir / f"{name}.jsonl"))
            out = args.results_dir / f"{backend}_{name}.json"
            out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            rows.append(_row(name, res))
            print(rows[-1], flush=True)
    table = header + "\n" + "\n".join(rows) + "\n"
    if args.table:
        args.table.parent.mkdir(parents=True, exist_ok=True)
        args.table.write_text(table, encoding="utf-8")
    print("\n" + table)
    print(f"Détails et erreurs : {args.results_dir}")


if __name__ == "__main__":
    main()
