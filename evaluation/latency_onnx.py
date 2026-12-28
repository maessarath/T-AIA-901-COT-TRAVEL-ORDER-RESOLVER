"""Vitesse réelle de l'étape 3 sur le laptop de la démo, avec le vrai modèle et de vrais audios.

    python evaluation/latency_onnx.py

À installer une fois : pip install numpy onnxruntime, puis python pipeline/transcription/install_kenlm.py
Avant : brancher le laptop sur le secteur et fermer les applications lourdes.
Mesure le temps de chaque étape (modèle acoustique, décodeur, villes), le chargement et la mémoire, puis affiche les textes.
Les audios sont ceux de data/fr_bj_voyage/audio (`spk01`), qui restent sur la machine.

Résultats : evaluation/latency_onnx_<machine>.csv (temps seulement, aucun texte ni audio).
"""
import argparse
import csv
import os
import socket
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def memory_mb():
    """Mémoire vive utilisée par ce programme (Linux)."""
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS"):
                return int(line.split()[1]) / 1024
    except OSError:
        pass
    return float("nan")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", type=Path, default=ROOT / "models" / "stt_fonfr")
    parser.add_argument("--audio", type=Path, default=ROOT / "data" / "fr_bj_voyage" / "audio")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if not (args.model / "model_int8.onnx").exists():
        sys.exit(f"Modèle absent de {args.model}. Télécharge d'abord la sortie du notebook 11.")
    files = sorted(args.audio.glob("*.wav"))
    if not files:
        sys.exit(f"Aucun fichier .wav dans {args.audio}.")

    from pipeline.referential import cities
    from pipeline.transcription.engine import SAMPLE_RATE, SpeechToText, read_wav

    start = time.perf_counter()
    stt = SpeechToText(args.model, [[name, *info["aliases"]] for name, info in cities().items()], args.threads)
    loading = time.perf_counter() - start
    print(f"{socket.gethostname()} : {os.cpu_count()} cœurs logiques, {args.threads} utilisés. "
          f"Chargement {loading:.1f} s, mémoire {memory_mb():.0f} Mo\n")

    audios = {f.name: read_wav(f) for f in files}
    first = next(iter(audios.values()))
    stt(first)  # chauffe
    rows = []
    for name, audio in audios.items():
        runs = [stt(audio) for _ in range(args.repeats)]
        times = {k: float(np.median([r.seconds[k] for r in runs])) for k in runs[0].seconds}
        rows.append({"fichier": name, "durée_s": round(len(audio) / SAMPLE_RATE, 2),
                     **{f"{k}_ms": round(1000 * v) for k, v in times.items()}, "total_ms": round(1000 * sum(times.values()))})
        print(f"{name} {rows[-1]['durée_s']:5.1f} s -> {rows[-1]['total_ms']:5d} ms | {runs[0].text}")

    print("\nRésumé (médiane | 95e centile), en ms :")
    for key in [k for k in rows[0] if k.endswith("_ms")]:
        values = [r[key] for r in rows]
        print(f"  {key[:-3]:11s} {np.median(values):6.0f} | {np.percentile(values, 95):6.0f}")
    rtf = sum(r["total_ms"] for r in rows) / 1000 / sum(r["durée_s"] for r in rows)
    print(f"RTF total : {rtf:.2f} (mode fichier : moins de 0,50 -> {'OUI' if rtf < 0.5 else 'NON'})")
    # Mode direct : on transcrit la fin de la phrase pendant que la personne parle ; il faut traiter 1 s bien plus vite qu'1 s
    for seconds in (1, 2, 5):
        piece = np.resize(first, seconds * SAMPLE_RATE)
        t = [stt(piece).seconds for _ in range(5)]
        print(f"Morceau de {seconds} s : {1000 * np.median([sum(x.values()) for x in t]):.0f} ms")
    print(f"Mémoire à la fin : {memory_mb():.0f} Mo")

    out = ROOT / "evaluation" / f"latency_onnx_{socket.gethostname()}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Temps écrits dans {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
