"""Contrôle du module complet de l'étape 3 sur le laptop : enlever les silences change-t-il la qualité et la vitesse ?

    python evaluation/check_step3.py

Compare, sur les 30 phrases de data/fr_bj_voyage (jeu de RÉGLAGE, voix de Dara) :
  A. l'audio entier donné au modèle ;
  B. le module livré : silences enlevés par le VAD, puis transcription.
Règle écrite avant la mesure : on garde B si le WER ne monte pas de plus de 1 point et si aucune ville n'est perdue ni inventée.

Résultats : evaluation/check_step3_<machine>.csv (chiffres seulement).
"""
import argparse
import csv
import socket
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import transcription as step3  # noqa: E402
from pipeline.contract import new_request  # noqa: E402
from pipeline.transcription.engine import SAMPLE_RATE, read_wav  # noqa: E402
from pipeline.transcription.postprocess import TOKEN, finish, plain  # noqa: E402

DATA = ROOT / "data" / "fr_bj_voyage"


def words(text):
    """Mots en minuscules, avec accents, sans ponctuation."""
    import unicodedata
    text = unicodedata.normalize("NFC", text.lower()).replace("’", "'")
    return [w for w in (t.group().strip(".,?!") for t in TOKEN.finditer(text)) if w]


def errors(reference, hypothesis):
    """Nombre minimal de mots à remplacer, ajouter ou enlever."""
    row = list(range(len(hypothesis) + 1))
    for i, r in enumerate(reference, 1):
        new = [i]
        for j, h in enumerate(hypothesis, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (r != h)))
        row = new
    return row[-1]


def find_cities(text, forms, official):
    tokens, found, i = [plain(t.group()).strip(".,?!") for t in TOKEN.finditer(text)], Counter(), 0
    while i < len(tokens):
        for size in (3, 2, 1):
            if tuple(tokens[i:i + size]) in forms:
                found[official[tuple(tokens[i:i + size])]] += 1
                i += size
                break
        else:
            i += 1
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args()
    with open(DATA / "fr_bj_voyage.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if (DATA / "audio" / Path(r["audio"]).name).is_file()]
    if not rows:
        sys.exit(f"Aucun audio dans {DATA / 'audio'}.")
    forms = step3._forms()
    official = {tuple(plain(m.group()) for m in TOKEN.finditer(n)): names[0] for names in step3._cities() for n in names}
    print("Chargement du modèle…", flush=True)
    step3.preload()

    total = {v: Counter() for v in "AB"}
    lines = []
    for r in rows:
        path = DATA / "audio" / Path(r["audio"]).name
        audio = read_wav(path)
        req = new_request({"type": "audio", "source": "file", "audio_path": str(path)})
        t0 = time.perf_counter()
        whole = finish(step3._engine()(audio).text, forms)
        t1 = time.perf_counter()
        module = step3.run(req)["transcription"]
        t2 = time.perf_counter()
        kept = sum(s["end"] - s["start"] for s in module["meta"]["segments"])
        reference, said = words(r["sentence"]), find_cities(r["sentence"], forms, official)
        line = {"audio": path.name, "durée_s": round(len(audio) / SAMPLE_RATE, 2), "parole_s": round(kept, 2)}
        for name, text, ms in (("A", whole, 1000 * (t1 - t0)), ("B", module["text"], 1000 * (t2 - t1))):
            got = find_cities(text, forms, official)
            line |= {f"{name}_erreurs": errors(reference, words(text)), f"{name}_villes": sum((said & got).values()),
                     f"{name}_inventées": sum((got - said).values()), f"{name}_ms": round(ms)}
            total[name] += Counter({"mots": len(reference), "erreurs": line[f"{name}_erreurs"], "dites": sum(said.values()),
                                    "trouvées": line[f"{name}_villes"], "inventées": line[f"{name}_inventées"]})
        lines.append(line)
        print(f"{path.name} {line['durée_s']:.1f} s, dont {kept:.1f} s de parole | A {line['A_ms']} ms, B {line['B_ms']} ms")
        print(f"   B : {module['text']}")
        if whole != module["text"]:
            print(f"   A : {whole}")

    print()
    wer = {}
    for name, label in (("A", "audio entier   "), ("B", "sans les silences")):
        t, ms = total[name], [x[f"{name}_ms"] for x in lines]
        wer[name] = 100 * t["erreurs"] / t["mots"]
        print(f"{name}. {label} : WER {wer[name]:.1f} %, villes {t['trouvées']}/{t['dites']}, inventées {t['inventées']}, "
              f"temps médian {np.median(ms):.0f} ms, 95e centile {np.percentile(ms, 95):.0f} ms")
    good = (wer["B"] - wer["A"] <= 1 and total["B"]["trouvées"] >= total["A"]["trouvées"]
            and total["B"]["inventées"] <= total["A"]["inventées"])
    print("Règle (WER +1 point au plus, villes égales) ->", "OK, on garde le découpage" if good else "NON, à regarder")
    out = ROOT / "evaluation" / f"check_step3_{socket.gethostname()}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(lines[0]))
        writer.writeheader()
        writer.writerows(lines)
    print(f"Chiffres écrits dans {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
