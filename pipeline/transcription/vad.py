"""Détection de la parole et découpage aux silences (étape 3, décision D1). Modèle Silero VAD 6.3 (licence MIT), ONNX, sans PyTorch.

- `has_speech(audio)` : rôle A, provisoire. Partira à l'étape 1 quand elle saura dire « aucune voix ».
- `speech_segments(audio)` : rôle B. Morceaux de parole de 15 s au plus : pas de silence envoyé au modèle, et une note vocale
  de plusieurs minutes devient une suite de morceaux courts.

Les morceaux sont coupés dans les silences. Si quelqu'un parle plus de 15 s sans pause, on coupe à l'endroit le plus calme.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16_000
FRAME = 512               # Silero lit des trames de 32 ms…
CONTEXT = 64              # …et garde les 4 ms précédentes
START, STOP = 0.5, 0.35   # on entre dans la parole au-dessus de 0,5, on en sort sous 0,35 (valeurs conseillées par Silero)
MIN_SPEECH = 0.20         # s : plus court, c'est un claquement ou un souffle
MIN_SILENCE = 0.30        # s : plus court, c'est une hésitation à l'intérieur d'une phrase
MARGIN = 0.25             # s gardées de chaque côté, pour ne pas couper une consonne
MAX_SEGMENT = 15.0        # s : la durée maximale vue à l'entraînement
JOIN_GAP = 1.0            # s : deux phrases séparées par moins que ça restent ensemble, si le total tient en 15 s


@lru_cache(maxsize=1)
def _session():
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    return ort.InferenceSession(str(Path(__file__).with_name("silero_vad.onnx")), options, providers=["CPUExecutionProvider"])


def speech_probabilities(audio):
    """Probabilité de parole pour chaque trame de 32 ms."""
    audio = np.asarray(audio, dtype=np.float32)
    audio = np.concatenate([np.zeros(CONTEXT, np.float32), audio, np.zeros(-len(audio) % FRAME, np.float32)])
    session, state, out = _session(), np.zeros((2, 1, 128), np.float32), []
    for start in range(0, len(audio) - CONTEXT, FRAME):
        p, state = session.run(None, {"input": audio[None, start:start + CONTEXT + FRAME], "state": state,
                                      "sr": np.array(SAMPLE_RATE, dtype=np.int64)})
        out.append(float(p[0, 0]))
    return np.array(out)


def _speech_runs(probabilities):
    """Suites de trames de parole (début, fin exclue), avant marges et regroupements."""
    runs, start, quiet = [], None, 0
    silence = round(MIN_SILENCE * SAMPLE_RATE / FRAME)
    for i, p in enumerate(probabilities):
        if start is None:
            if p >= START:
                start, quiet = i, 0
        elif p >= STOP:
            quiet = 0
        else:
            quiet += 1
            if quiet >= silence:
                runs.append((start, i - quiet + 1))
                start = None
    if start is not None:
        runs.append((start, len(probabilities) - quiet))
    return [(a, b) for a, b in runs if (b - a) * FRAME >= MIN_SPEECH * SAMPLE_RATE]


def _split_long(start, end, probabilities, limit):
    """Coupe une parole trop longue à la trame la plus calme de la deuxième moitié de chaque morceau."""
    pieces = []
    while end - start > limit:
        low = start + limit // 2
        cut = low + int(np.argmin(probabilities[low:start + limit]))
        pieces.append((start, cut))
        start = cut
    return pieces + [(start, end)]


def speech_segments(audio, probabilities=None):
    """Morceaux de parole : liste de (premier échantillon, dernier exclu), dans l'ordre, sans chevauchement."""
    probabilities = speech_probabilities(audio) if probabilities is None else probabilities
    margin = int(MARGIN * SAMPLE_RATE)
    limit = int((MAX_SEGMENT - 2 * MARGIN) * SAMPLE_RATE) // FRAME
    groups = []
    for a, b in _speech_runs(probabilities):
        near = groups and (a - groups[-1][1]) * FRAME <= JOIN_GAP * SAMPLE_RATE and b - groups[-1][0] <= limit
        if near:
            groups[-1][1] = b
        else:
            groups.append([a, b])
    pieces = [piece for a, b in groups for piece in _split_long(a, b, probabilities, limit)]
    out = []
    for k, (a, b) in enumerate(pieces):  # marge de chaque côté, sans dépasser le milieu du silence voisin
        before = (pieces[k - 1][1] + a) * FRAME // 2 if k else 0
        after = (b + pieces[k + 1][0]) * FRAME // 2 if k + 1 < len(pieces) else len(audio)
        out.append((max(a * FRAME - margin, before), min(b * FRAME + margin, after, len(audio))))
    return out


def has_speech(audio):
    """Rôle A : y a-t-il au moins un morceau de parole ?"""
    return bool(_speech_runs(speech_probabilities(audio)))
