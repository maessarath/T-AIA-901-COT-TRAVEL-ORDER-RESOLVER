"""Latence de l'ASR sur le CPU de la démo : CTC (Omnilingual 300M et 1B) contre whisper-small.

Étape 2 du test de décision (docs/transcription_architecture_v2.md, section 9).

Ce que le script mesure
    Pour chaque modèle et chaque durée d'audio (1, 2, 5, 10, 15 s) : le temps pour transcrire
    un morceau, en médiane et en p95 sur plusieurs répétitions, et le RTF (temps de calcul ÷ durée).

Pourquoi des poids aléatoires pour les CTC
    Le temps de calcul dépend de l'architecture (nombre de couches, taille), pas de la valeur des
    poids : un CTC de 300M fait exactement les mêmes multiplications, qu'il connaisse le fon ou non.
    On construit donc les modèles à partir de leur configuration seule, sans télécharger les poids
    (1,3 Go et 3,7 Go). La qualité se mesure ailleurs (Kaggle) ; ici, seulement la vitesse.

Variantes
    ctc-300m-fp32, ctc-300m-int8 : le CTC de 300M, en float32 et quantifié en int8 (poids des couches
    linéaires sur 8 bits, comme le int8 de faster-whisper) ;
    ctc-1b-fp32, ctc-1b-int8 : le même pour le 1B ;
    whisper-small-int8 : la référence actuelle (faster-whisper, int8, beam_size=1), si installé.

Lancer (depuis la racine du dépôt, laptop branché sur secteur, rien d'autre de lourd ouvert)
    pip install torch transformers numpy soundfile faster-whisper
    python evaluation/latency_cpu.py

Résultat : un tableau à l'écran et evaluation/latency_cpu_<machine>.csv.
"""
from __future__ import annotations

import argparse
import csv
import glob
import os
import platform
import socket
import statistics
import time
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SR = 16_000

# Configurations des CTC convertis au format transformers (Wav2Vec2ForCTC).
# Si le téléchargement de config.json échoue (pas d'Internet), on utilise les valeurs ci-dessous,
# qui reprennent les tailles publiées : 24 couches de 1024 (300M), 48 couches de 1280 (1B).
CTC_MODELS = {
    "ctc-300m": {"repo": "aadel4/omniASR-CTC-300M-v2",
                 "fallback": dict(hidden_size=1024, num_hidden_layers=24, num_attention_heads=16,
                                  intermediate_size=4096)},
    "ctc-1b": {"repo": "aadel4/omniASR-CTC-1B-v2",
               "fallback": dict(hidden_size=1280, num_hidden_layers=48, num_attention_heads=16,
                                intermediate_size=5120)},
}
VOCAB_SIZE = 10_288  # vocabulaire SentencePiece d'Omnilingual (taille de la tête CTC)


def load_speech(seconds_needed: float) -> np.ndarray:
    """Un long signal de vraie parole : les WAV de FR-BJ-voyage mis bout à bout (bruit si absents)."""
    files = sorted(glob.glob(str(ROOT / "data/fr_bj_voyage/audio/*.wav")))
    chunks, total = [], 0.0
    if files:
        import soundfile as sf
        for f in files:
            audio, sr = sf.read(f, dtype="float32")
            if audio.ndim > 1:
                audio = audio.mean(axis=1)
            if sr != SR:
                continue
            chunks.append(audio)
            total += len(audio) / SR
            if total >= seconds_needed:
                break
    if total < seconds_needed:
        print("  (pas assez d'audio FR-BJ-voyage : complété par du bruit, sans effet sur les CTC)")
        rng = np.random.default_rng(0)
        chunks.append(0.05 * rng.standard_normal(int((seconds_needed - total + 1) * SR)).astype(np.float32))
    return np.concatenate(chunks)


def build_ctc(name: str):
    import torch
    from transformers import Wav2Vec2Config, Wav2Vec2ForCTC

    spec = CTC_MODELS[name]
    try:
        config = Wav2Vec2Config.from_pretrained(spec["repo"])
        source = spec["repo"]
    except Exception as exc:  # pas d'Internet, dépôt indisponible...
        config = Wav2Vec2Config(vocab_size=VOCAB_SIZE, do_stable_layer_norm=True, feat_extract_norm="layer",
                                **spec["fallback"])
        source = f"configuration de secours ({type(exc).__name__})"
    model = Wav2Vec2ForCTC(config).eval()
    n_params = sum(p.numel() for p in model.parameters())
    print(f"  {name} : {n_params / 1e6:.0f} M paramètres, {config.num_hidden_layers} couches "
          f"de {config.hidden_size} ({source})")
    return model, torch


def ctc_runner(model, torch, int8: bool):
    if int8:
        with warnings.catch_warnings():  # l'API est annoncée comme dépréciée, mais fonctionne encore
            warnings.simplefilter("ignore")
            model = torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)

    def run(audio: np.ndarray):
        x = (audio - audio.mean()) / (audio.std() + 1e-7)  # normalisation attendue par les modèles wav2vec2
        with torch.inference_mode():
            logits = model(torch.from_numpy(x).unsqueeze(0)).logits
            return logits.argmax(dim=-1)  # décodage glouton : le beam search se mesurera à part

    return run


def whisper_runner(threads: int):
    from faster_whisper import WhisperModel

    model = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=threads)

    def run(audio: np.ndarray):
        segments, _ = model.transcribe(audio, language="fr", beam_size=1)
        return [s.text for s in segments]  # le calcul a lieu pendant le parcours des segments

    return run


def measure(run, audio: np.ndarray, durations: list[float], repeats: int) -> list[dict]:
    rows = []
    run(audio[: int(2 * SR)])  # chauffe : premier appel plus lent (allocations, chargement)
    for d in durations:
        piece = audio[: int(d * SR)]
        times = []
        for _ in range(repeats):
            start = time.perf_counter()
            run(piece)
            times.append(time.perf_counter() - start)
        med = statistics.median(times)
        p95 = float(np.percentile(times, 95))
        rows.append({"duration_s": d, "median_s": round(med, 3), "p95_s": round(p95, 3),
                     "rtf": round(med / d, 3)})
        print(f"    {d:5.1f} s d'audio : médiane {med:6.3f} s, p95 {p95:6.3f} s, RTF {med / d:5.2f}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--threads", type=int, default=4, help="cœurs utilisés (4 sur le laptop de démo)")
    parser.add_argument("--durations", type=float, nargs="+", default=[1, 2, 5, 10, 15])
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--models", nargs="+",
                        default=["ctc-300m-fp32", "ctc-300m-int8", "ctc-1b-fp32", "ctc-1b-int8",
                                 "whisper-small-int8"])
    parser.add_argument("--out", default=None, help="CSV de sortie")
    args = parser.parse_args()

    import torch
    torch.set_num_threads(args.threads)
    print(f"Machine : {socket.gethostname()} · {platform.processor() or platform.machine()} · "
          f"{os.cpu_count()} cœurs logiques · {args.threads} utilisés · torch {torch.__version__}")

    audio = load_speech(max(args.durations) + 2)
    results, built = [], {}
    for name in args.models:
        print(f"\n{name}")
        try:
            if name.startswith("ctc-"):
                base, variant = name.rsplit("-", 1)
                if base not in built:
                    built[base] = build_ctc(base)
                model, torch_mod = built[base]
                run = ctc_runner(model, torch_mod, int8=(variant == "int8"))
            elif name == "whisper-small-int8":
                run = whisper_runner(args.threads)
            else:
                print("  modèle inconnu, ignoré")
                continue
        except ImportError as exc:
            print(f"  ignoré : {exc}")
            continue
        for row in measure(run, audio, args.durations, args.repeats):
            results.append({"model": name, **row})

    out = Path(args.out) if args.out else ROOT / "evaluation" / f"latency_cpu_{socket.gethostname()}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["model", "duration_s", "median_s", "p95_s", "rtf"])
        writer.writeheader()
        writer.writerows(results)
    print(f"\nRésultats écrits dans {out}")


if __name__ == "__main__":
    main()
