"""Moteur de transcription fon + français de l'étape 3 : de l'audio au texte. Ne dépend ni de PyTorch ni de transformers.

    audio 16 kHz -> modèle acoustique (ONNX int8) -> décodeur + modèles de langue -> villes par le son -> texte

Le même fichier sert dans le notebook 10 (mesure de la qualité) et sur le laptop (démo) : ce qu'on mesure est ce qu'on livre.

Le dossier du modèle (`models/stt_fonfr/`, produit par le notebook 10, jamais versionné) contient :
    model_int8.onnx, vocab.json, config.json, lm/{fon,francais,voyage}.bin et lm/{...}_words.txt
"""
import json
import time
import unicodedata
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

try:
    from .city_finder import CityFinder
    from .ctc_decoder import LN10, BeamDecoder, MixedLM
except ImportError:  # notebook Kaggle : les fichiers sont côte à côte, hors du paquet
    from city_finder import CityFinder
    from ctc_decoder import LN10, BeamDecoder, MixedLM

SAMPLE_RATE = 16_000
MIN_SECONDS = 0.1   # en dessous, le modèle n'a pas assez de trames
MAX_SECONDS = 30.0  # au-delà, la mémoire explose : il faut découper aux silences avant (vad.py, D1)
LM_NAMES = ("fon", "francais", "voyage")


@dataclass
class Transcript:
    text: str                                     # texte final ; vide si rien n'est compris (ASR_EMPTY)
    heard: str = ""                               # texte avant la recherche des villes
    cities: list = field(default_factory=list)    # villes corrigées par le son
    seconds: dict = field(default_factory=dict)   # temps de chaque étape


def read_wav(path):
    """WAV du contrat (16 kHz, mono, 16 bits) -> float32 entre -1 et 1."""
    with wave.open(str(path), "rb") as w:
        found = (w.getframerate(), w.getnchannels(), w.getsampwidth())
        if found != (SAMPLE_RATE, 1, 2):
            raise ValueError(f"{path} : attendu 16 kHz mono 16 bits, reçu {found}")
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def normalize(audio):
    """Moyenne 0, écart-type 1 : ce que le modèle a vu à l'entraînement (Wav2Vec2FeatureExtractor)."""
    audio = np.asarray(audio, dtype=np.float32)
    return (audio - audio.mean()) / np.sqrt(audio.var() + 1e-7)


class AcousticModel:
    """audio -> log-probabilités (trames de 20 ms, symboles)."""

    def __init__(self, onnx_file, threads=4):
        import onnxruntime as ort
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(onnx_file), options, providers=["CPUExecutionProvider"])

    def __call__(self, audio):
        logits = self.session.run(None, {"audio": normalize(audio)[None]})[0][0]
        top = logits.max(-1, keepdims=True)
        return logits - top - np.log(np.exp(logits - top).sum(-1, keepdims=True))


def load_decoder(folder, vocab, config):
    """Décodeur du notebook 08 : trois modèles de langue mélangés mot par mot."""
    import kenlm
    folder = Path(folder)
    models = [kenlm.Model(str(folder / f"{n}.bin")) for n in LM_NAMES]
    words = set()
    for n in LM_NAMES:
        words |= set((folder / f"{n}_words.txt").read_text(encoding="utf-8").split())
    v, fr = config["part_voyage"], config["part_fr"]
    lm = MixedLM(models, [(1 - v) * (1 - fr), (1 - v) * fr, v])
    decoder = BeamDecoder(vocab, lm=lm, words=words, beta=config["beta"], oov=config["oov"])
    decoder.alpha = config["alpha"] * LN10
    return decoder


class SpeechToText:
    def __init__(self, folder, cities, threads=4):
        """folder : dossier du modèle. cities : liste de listes [nom officiel, alias, alias…]."""
        folder = Path(folder)
        self.config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        self.vocab = json.loads((folder / "vocab.json").read_text(encoding="utf-8"))
        self.acoustic = AcousticModel(folder / "model_int8.onnx", threads)
        self.decoder = load_decoder(folder / "lm", self.vocab, self.config)
        self.finder = CityFinder(self.vocab, cities, self.config["with_context"], self.config["without_context"])

    def decode(self, logp):
        """Log-probabilités -> texte final. Séparé du modèle acoustique pour pouvoir mesurer chaque partie."""
        t0 = time.perf_counter()
        heard = self.decoder.decode(logp)
        t1 = time.perf_counter()
        if not any(unicodedata.category(c).startswith("L") for c in heard):  # ni lettre ni mot : rien n'a été compris
            return Transcript("", heard, [], {"décodeur": t1 - t0, "villes": 0.0})
        text, chosen = self.finder(logp, heard)
        return Transcript(text, heard, [c.city for c in chosen], {"décodeur": t1 - t0, "villes": time.perf_counter() - t1})

    def __call__(self, audio):
        """audio : float32, 16 kHz, mono, 30 s au plus."""
        seconds = len(audio) / SAMPLE_RATE
        if seconds < MIN_SECONDS:
            return Transcript("")
        if seconds > MAX_SECONDS:
            raise ValueError(f"Audio de {seconds:.0f} s : découpe-le en morceaux de {MAX_SECONDS:.0f} s au plus.")
        t0 = time.perf_counter()
        logp = self.acoustic(audio)
        acoustic = time.perf_counter() - t0
        result = self.decode(logp)
        result.seconds = {"acoustique": acoustic, **result.seconds}
        return result
