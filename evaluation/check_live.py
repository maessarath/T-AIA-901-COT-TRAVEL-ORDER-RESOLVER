"""Mode direct, simulé sur le laptop : quel délai entre la fin de la parole et le texte, et à quel prix en qualité ?

    python evaluation/check_live.py          (environ 5 à 10 minutes, laptop sur secteur)

On rejoue les 30 phrases de data/fr_bj_voyage (jeu de RÉGLAGE, voix de Dara) par morceaux de 100 ms, comme un micro.
Le temps de calcul est vraiment mesuré ; l'attente entre les morceaux est calculée, pas subie.

Fin de parole : confirmée après 300 ms de silence, mais le dernier calcul part dès 100 ms. Si la personne reprend, on jette
ce calcul et on continue.

Règle écrite avant la mesure, par rapport au module en mode fichier : WER +1 point au plus, une ville perdue au plus, aucune
inventée en plus, et moins de 80 % du temps passé à calculer (sinon le laptop prend du retard). Parmi les réglages qui la
respectent, on garde le plus rapide.

Résultats : evaluation/check_live_<machine>.csv (chiffres seulement).
"""
import csv
import socket
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]

from check_step3 import DATA, errors, find_cities, words  # noqa: E402

from pipeline import transcription as step3  # noqa: E402
from pipeline.transcription import vad  # noqa: E402
from pipeline.transcription.engine import SAMPLE_RATE, read_wav  # noqa: E402
from pipeline.transcription.postprocess import TOKEN, finish, plain  # noqa: E402
from pipeline.transcription.streaming import LiveTranscriber  # noqa: E402

CONFIRM, GUESS = 0.30, 0.10  # s de silence : fin confirmée, dernier calcul lancé
SETTINGS = {"1,0 / 0,3 / 0,5": (1.0, 0.3, 0.5), "1,5 / 0,4 / 0,75": (1.5, 0.4, 0.75),
            "2,0 / 0,5 / 1,0": (2.0, 0.5, 1.0), "3,0 / 0,5 / 1,0": (3.0, 0.5, 1.0)}
FILE_MODE = "mode fichier"


def live(engine, audio, setting):
    """Rend (texte, secondes entre la fin du son utile et le texte, part du temps passée à calculer)."""
    stt = LiveTranscriber(engine, *setting)
    piece, free = SAMPLE_RATE // 10, 0.0
    for i in range(0, len(audio), piece):
        if stt.push(audio[i:i + piece]):
            received, seconds = stt.passes[-1]
            free = max(free, received / SAMPLE_RATE) + seconds  # un calcul attend la fin du précédent
    before = sum(s for _, s in stt.passes)
    result = stt.finish()
    end = len(audio) / SAMPLE_RATE
    return result.text, max(free - end, 0.0) + sum(result.seconds.values()), before / end


def main():
    with open(DATA / "fr_bj_voyage.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if (DATA / "audio" / Path(r["audio"]).name).is_file()]
    forms = step3._forms()
    official = {tuple(plain(m.group()) for m in TOKEN.finditer(n)): names[0] for names in step3._cities() for n in names}
    print("Chargement du modèle…", flush=True)
    step3.preload()
    engine = step3._engine()

    total, delays, loads, lines = {}, {}, {}, []
    for number, r in enumerate(rows, 1):
        name = Path(r["audio"]).name
        audio = read_wav(DATA / "audio" / name)
        pieces = vad.speech_segments(audio)
        if not pieces:
            print(f"{name} : aucune parole trouvée, ignoré")
            continue
        start, end = pieces[0][0], pieces[-1][1]
        spoken = end - round(vad.MARGIN * SAMPLE_RATE)  # fin de la parole, sans la marge du VAD
        reference, said = words(r["sentence"]), find_cities(r["sentence"], forms, official)
        texts = {}
        result = engine(audio[start:end])
        texts[FILE_MODE] = (result.text, CONFIRM + sum(result.seconds.values()), 0.0)
        for label, setting in SETTINGS.items():
            text, seconds, load = live(engine, audio[start:spoken + round(GUESS * SAMPLE_RATE)], setting)
            texts[label] = (text, max(CONFIRM, GUESS + seconds), load)
        for label, (text, delay, load) in texts.items():
            text = finish(text, forms)
            got = find_cities(text, forms, official)
            t = {"mots": len(reference), "erreurs": errors(reference, words(text)), "dites": sum(said.values()),
                 "trouvées": sum((said & got).values()), "inventées": sum((got - said).values())}
            total.setdefault(label, Counter()).update(t)
            delays.setdefault(label, []).append(1000 * delay)
            loads.setdefault(label, []).append(100 * load)
            lines.append({"audio": name, "réglage": label, "parole_s": round((spoken - start) / SAMPLE_RATE, 2), **t,
                          "délai_ms": round(1000 * delay), "calcul_%": round(100 * load)})
        print(f"{number}/{len(rows)} {name} : " + ", ".join(f"{1000 * v[1]:.0f}" for v in texts.values()) + " ms", flush=True)

    print("\nRéglage = son déjà connu redonné / fin jugée pas sûre / son neuf avant un calcul, en secondes")
    print(f"{'réglage':18s} {'WER':>6s} {'villes':>8s} {'inv.':>5s} {'délai médian':>13s} {'95e cent.':>10s} {'calcul':>7s}")
    good = {}
    wer = {k: 100 * t["erreurs"] / t["mots"] for k, t in total.items()}
    for label, t in total.items():
        median, p95 = np.median(delays[label]), np.percentile(delays[label], 95)
        load = np.median(loads[label])
        base = total[FILE_MODE]
        ok = (wer[label] <= wer[FILE_MODE] + 1 and t["trouvées"] >= base["trouvées"] - 1
              and t["inventées"] <= base["inventées"] and load < 80)
        if label != FILE_MODE and ok:
            good[label] = median
        print(f"{label:18s} {wer[label]:5.1f}% {t['trouvées']:4d}/{t['dites']:<3d} {t['inventées']:5d} {median:10.0f} ms "
              f"{p95:7.0f} ms {load:5.0f} %  {'' if label == FILE_MODE else 'OK' if ok else 'refusé'}")
    print("Délai = de la fin de la parole au texte, silence de détection compris (300 ms).")
    print("\nRÉGLAGE RETENU :", min(good, key=good.get) if good else "aucun, on regarde ensemble")
    out = ROOT / "evaluation" / f"check_live_{socket.gethostname()}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(lines[0]))
        writer.writeheader()
        writer.writerows(lines)
    print(f"Chiffres écrits dans {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
