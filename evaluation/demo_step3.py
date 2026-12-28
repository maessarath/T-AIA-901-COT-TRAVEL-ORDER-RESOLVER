"""Démonstration de l'étape 3, pas à pas : ce que devient une phrase, du son au texte.

    python evaluation/demo_step3.py data/fr_bj_voyage/audio/spk01_024.wav     un fichier audio (tout format si ffmpeg est là)
    python evaluation/demo_step3.py --mic 6                                   6 secondes au micro
    … --pause                                                                 attend Entrée entre les étapes
    … --texte                                                                 seulement le texte de chaque morceau (longs audios)

Utilise exactement les fonctions du module livré (pipeline/transcription). Le micro passe par `arecord` (Linux) ; l'enregistrement
est supprimé à la fin.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import transcription as step3  # noqa: E402
from pipeline.transcription import vad  # noqa: E402
from pipeline.transcription.ctc_decoder import greedy  # noqa: E402
from pipeline.transcription.engine import SAMPLE_RATE, read_wav  # noqa: E402
from pipeline.transcription.postprocess import finish  # noqa: E402

BOLD, DIM, GREEN, RESET = ("\033[1m", "\033[2m", "\033[32m", "\033[0m") if sys.stdout.isatty() else ("",) * 4
WIDTH = min(shutil.get_terminal_size((100, 20)).columns, 110)


def title(number, text, where, pause):
    if pause and number > 1:
        input(f"{DIM}   Entrée pour continuer{RESET}")
    print(f"\n{BOLD}{number}. {text}{RESET}   {DIM}{where}{RESET}")


def load(args, folder):
    """Fichier ou micro -> WAV 16 kHz mono 16 bits, le format du contrat."""
    wav = Path(folder) / "demo.wav"
    if args.mic:
        input(f"Prêt ? Appuie sur Entrée, puis parle pendant {args.mic} secondes.")
        command = ["arecord", "-q", "-f", "S16_LE", "-r", str(SAMPLE_RATE), "-c", "1", "-d", str(args.mic), str(wav)]
        print("Parle…", flush=True)
    else:
        try:
            return read_wav(args.audio)
        except Exception:  # pas encore au bon format
            command = ["ffmpeg", "-y", "-loglevel", "error", "-i", args.audio, "-ac", "1", "-ar", str(SAMPLE_RATE),
                       "-sample_fmt", "s16", str(wav)]
    if shutil.which(command[0]) is None:
        sys.exit(f"{command[0]} n'est pas installé.")
    if subprocess.run(command).returncode:
        sys.exit("Impossible de lire ou d'enregistrer cet audio.")
    return read_wav(wav)


def path_line(logp, vocab):
    """Le meilleur symbole de chaque trame de 20 ms. · = blank, ␣ = espace. Une marque seule est posée sur ◌."""
    names = {i: c for c, i in vocab.items()} | {0: "·", 1: "?", vocab["|"]: "␣"}
    return "".join(names[int(i)] if len(names[int(i)]) > 1 or not 0x300 <= ord(names[int(i)]) <= 0x36F else "◌" + names[int(i)]
                   for i in logp.argmax(-1))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("audio", nargs="?")
    parser.add_argument("--mic", type=int, metavar="SECONDES")
    parser.add_argument("--pause", action="store_true")
    parser.add_argument("--texte", action="store_true")
    args = parser.parse_args()
    if bool(args.audio) == bool(args.mic):
        parser.error("donne un fichier audio, ou --mic SECONDES")

    print("Chargement du modèle…", flush=True)
    step3.preload()
    engine = step3._engine()
    with tempfile.TemporaryDirectory() as folder:
        audio = load(args, folder)

    if args.texte:
        t0, pieces = time.perf_counter(), vad.speech_segments(audio)
        for a, b in pieces:
            print(f"   [{a / SAMPLE_RATE // 60:.0f}:{a / SAMPLE_RATE % 60:04.1f}] {finish(engine(audio[a:b]).text, step3._forms())}", flush=True)
        spent = time.perf_counter() - t0
        print(f"\n   {len(audio) / SAMPLE_RATE:.0f} s d'audio, {len(pieces)} morceau(x), {spent:.1f} s de calcul "
              f"(RTF {spent * SAMPLE_RATE / len(audio):.2f})")
        return

    title(1, "Où est la parole ?", "vad.py · speech_segments", args.pause)
    t0 = time.perf_counter()
    probabilities = vad.speech_probabilities(audio)
    pieces = vad.speech_segments(audio, probabilities)
    vad_ms = 1000 * (time.perf_counter() - t0)
    columns = np.array_split(probabilities, min(WIDTH - 6, len(probabilities)))
    print("   " + "".join(" ▁▂▃▄▅▆▇█"[int(8 * c.mean())] for c in columns))
    kept = sum(b - a for a, b in pieces) / SAMPLE_RATE
    print(f"   {len(audio) / SAMPLE_RATE:.1f} s d'audio, {kept:.1f} s gardées, {len(pieces)} morceau(x)")
    if not pieces:
        print("\n   Aucune parole : le module renvoie l'erreur ASR_EMPTY.")
        return

    texts, spent = [], {"parole": vad_ms}
    for number, (a, b) in enumerate(pieces, 1):
        if len(pieces) > 1:
            print(f"\n{BOLD}— Morceau {number}/{len(pieces)} : de {a / SAMPLE_RATE:.1f} à {b / SAMPLE_RATE:.1f} s —{RESET}")
        title(2, "Quel symbole toutes les 20 ms ?", "engine.py · AcousticModel", args.pause)
        t0 = time.perf_counter()
        logp = engine.acoustic(audio[a:b])
        t1 = time.perf_counter()
        print(f"   {logp.shape[0]} trames × {logp.shape[1]} symboles. Le meilleur de chaque trame :")
        line = path_line(logp, engine.vocab)
        for k in range(0, len(line), WIDTH - 6):
            print("   " + line[k:k + WIDTH - 6])

        title(3, "Sans modèle de langue : on fusionne les répétitions, on retire les ·", "ctc_decoder.py · greedy", args.pause)
        print("   " + greedy(logp, engine.vocab))

        title(4, "Avec les modèles de langue fon, français et voyage", "ctc_decoder.py · BeamDecoder.decode", args.pause)
        t2 = time.perf_counter()
        heard = engine.decoder.decode(logp)
        t3 = time.perf_counter()
        print("   " + heard)

        title(5, "Un mot mal écrit est-il une ville ? On retourne à l'audio", "city_finder.py · CityFinder", args.pause)
        t4 = time.perf_counter()
        candidates = engine.finder.candidates(logp, heard, worst=-1.5, everywhere=False)
        chosen = engine.finder.choose(candidates)
        text = engine.finder.rewrite(heard, chosen)
        t5 = time.perf_counter()
        words = heard.replace("'", " ").replace("-", " ").split()
        shown = {}
        for c in sorted(candidates, key=lambda c: -c.score):
            if c not in chosen and any(c.first <= o.last and o.first <= c.last for o in chosen):
                continue  # même endroit qu'une ville déjà acceptée
            shown.setdefault((c.first, c.last), c)
        for c in sorted(shown.values(), key=lambda c: c.first):
            said = " ".join(words[c.first:c.last + 1]) if c.last < len(words) else "?"
            verdict = f"{GREEN}accepté{RESET}" if c in chosen else "refusé"
            print(f"   « {said} » ressemble à {c.form} : score {c.score:.2f} (limite {engine.finder.with_context}) -> {verdict}")
        if not shown:
            print("   Rien à corriger : les villes sont déjà bien écrites, ou aucun mot n'y ressemble après un mot de trajet.")
        texts.append(text)
        for name, value in (("modèle acoustique", t1 - t0), ("décodeur", t3 - t2), ("villes", t5 - t4)):
            spent[name] = spent.get(name, 0) + 1000 * value

    title(6, "Mise en forme et résultat", "postprocess.py · finish", args.pause)
    final = finish(" ".join(t for t in texts if t), step3._forms())
    print(f"   {BOLD}{GREEN}{final or '(rien de compris : ASR_EMPTY)'}{RESET}")
    print(f"\n   {DIM}" + ", ".join(f"{k} {v:.0f} ms" for k, v in spent.items()) + f" ; total {sum(spent.values()):.0f} ms{RESET}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        os._exit(1)
