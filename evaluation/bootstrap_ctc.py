"""Bootstrap apparié par locuteur : l'écart de CER/WER entre deux systèmes est-il réel ?

Usage :
    python evaluation/bootstrap_ctc.py evaluation/ctc04/ctc_A_vs_B_jml011.csv A B \
        --split evaluation/omnilingual/splits/test.csv

Principe : on retire au hasard 10 000 fois les locuteurs du test (avec remise), on recalcule à chaque
fois l'écart entre les deux systèmes sur les clips de ces locuteurs, et on regarde l'intervalle qui
contient 95 % des écarts. S'il contient 0, on ne peut pas dire qu'un système est meilleur.
On tire des locuteurs, pas des clips : les clips d'un même locuteur se ressemblent, les tirer un par un
donnerait un intervalle trop étroit (trop optimiste).

Normalisation identique à `compute_scores` (asr_fon.ipynb) : minuscules, sans ponctuation, tons gardés
ou retirés. Le CER compte aussi les espaces, comme jiwer.
"""
import argparse
import csv
import random
import re
import unicodedata

FIX = {"ε": "ɛ", "Ε": "Ɛ", "Ð": "Ɖ", "‚": ",", "‘": "'", "’": "'",
       '"': "", "“": "", "”": "", "«": "", "»": "", "*": ""}


def clean_text(text):
    text = "".join(FIX.get(c, c) for c in unicodedata.normalize("NFC", text))
    text = re.sub(r"\s+([.,;:!?])", r"\1", " ".join(text.split()))
    return unicodedata.normalize("NFC", text).strip()


def normalize(text, keep_tones=True):
    text = clean_text(text).lower()
    if not keep_tones:
        text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    text = unicodedata.normalize("NFD", text)
    text = "".join(c if c.isalnum() or c in " '" or unicodedata.category(c) == "Mn" else " " for c in text)
    return unicodedata.normalize("NFC", " ".join(text.split()))


def edits(a, b):
    """Distance de Levenshtein entre deux séquences (caractères ou mots)."""
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("predictions")
    ap.add_argument("sys1")
    ap.add_argument("sys2")
    ap.add_argument("--split", required=True, help="test.csv avec les colonnes id et speaker_id")
    ap.add_argument("--draws", type=int, default=10000)
    args = ap.parse_args()

    speaker = {r["id"]: r["speaker_id"] for r in csv.DictReader(open(args.split, encoding="utf-8"))}
    rows = list(csv.DictReader(open(args.predictions, encoding="utf-8")))
    metrics = {"CER": (True, list), "WER": (True, str.split),
               "CER sans tons": (False, list), "WER sans tons": (False, str.split)}

    # Pour chaque clip : longueur de la référence et nombre d'erreurs de chaque système
    counts = {m: [] for m in metrics}
    for r in rows:
        for m, (keep, unit) in metrics.items():
            ref = unit(normalize(r["reference"], keep))
            counts[m].append((len(ref), edits(ref, unit(normalize(r[args.sys1], keep))),
                              edits(ref, unit(normalize(r[args.sys2], keep)))))

    groups = {}
    for k, r in enumerate(rows):
        groups.setdefault(speaker[r["id"]], []).append(k)
    groups = list(groups.values())
    rng = random.Random(0)
    print(f"{len(rows)} clips, {len(groups)} locuteurs, {args.draws} tirages\n")
    print(f"{'métrique':15s} {args.sys1:>7s} {args.sys2:>7s} {'écart':>7s}   IC 95 % de l'écart   P({args.sys2} meilleur)")
    for m, c in counts.items():
        n, e1, e2 = (sum(x[i] for x in c) for i in range(3))
        diffs = []
        for _ in range(args.draws):
            idx = [k for g in (rng.choice(groups) for _ in groups) for k in g]
            nn = sum(c[k][0] for k in idx)
            diffs.append(100 * (sum(c[k][2] for k in idx) - sum(c[k][1] for k in idx)) / nn)
        diffs.sort()
        lo, hi = diffs[int(0.025 * args.draws)], diffs[int(0.975 * args.draws)]
        p = sum(d < 0 for d in diffs) / args.draws
        print(f"{m:15s} {100 * e1 / n:7.2f} {100 * e2 / n:7.2f} {100 * (e2 - e1) / n:+7.2f}   [{lo:+.2f} ; {hi:+.2f}]"
              f"        {p:.3f}")


if __name__ == "__main__":
    main()
