"""Convertit des enregistrements de téléphone en WAV 16 kHz mono 16 bits (format du contrat du pipeline).

Les fichiers bruts doivent s'appeler 001.m4a, 002.m4a, … (numéro de la phrase dans README.md).
Tous les formats lus par FFmpeg conviennent : m4a, mp4 (iPhone), mp3, ogg, opus, aac, wav…
Pour un mp4 avec image, seule la piste audio est lue.

Usage :
    pip install av numpy
    python data/fr_bj_voyage/to_wav16k.py <dossier_brut> data/fr_bj_voyage/audio --speaker spk01
"""

import argparse
import wave
from pathlib import Path

import av
import numpy as np

SAMPLE_RATE = 16000


def to_wav16k(src, dst):
    """Décode `src`, le rééchantillonne en 16 kHz mono 16 bits et l'écrit dans `dst`. Renvoie la durée en secondes."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
    chunks = []
    with av.open(str(src)) as container:
        for frame in container.decode(audio=0):
            chunks += [out.to_ndarray().reshape(-1) for out in resampler.resample(frame)]
    chunks += [out.to_ndarray().reshape(-1) for out in resampler.resample(None)]  # vide le tampon du rééchantillonneur

    pcm = np.concatenate(chunks).astype(np.int16)
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.tobytes())
    return len(pcm) / SAMPLE_RATE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("raw_dir", type=Path, help="dossier des enregistrements bruts (001.m4a, 002.m4a, …)")
    parser.add_argument("out_dir", type=Path, help="dossier de sortie des WAV")
    parser.add_argument("--speaker", default="spk01", help="identifiant du locuteur (spk01, spk02, …)")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    all_files = sorted(f for f in args.raw_dir.iterdir() if f.is_file() and not f.name.startswith("."))
    files = [f for f in all_files if f.stem.isdigit()]
    for f in all_files:
        if f not in files:
            print(f"IGNORÉ {f.name} : renomme-le avec le numéro de la phrase (ex. 007.mp4)")
    for src in files:
        dst = args.out_dir / f"{args.speaker}_{int(src.stem):03d}.wav"
        duration = to_wav16k(src, dst)
        print(f"{src.name:>12} -> {dst.name}  ({duration:.1f} s)")
    print(f"{len(files)} fichiers convertis.")


if __name__ == "__main__":
    main()
