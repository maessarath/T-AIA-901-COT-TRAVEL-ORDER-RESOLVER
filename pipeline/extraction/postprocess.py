"""Corrections après coup des lieux trouvés par un modèle (Transformer).

Deux erreurs observées sur les jeux de test v1, que le modèle seul commet encore :
    1. nom composé coupé : « Grand Popo » → « Popo », « so-ava » → « -ava », « Dassa-Zoumè » → « Dassa » ;
       → un lieu qui commence ou finit par un tiret reprend le mot voisin ; un lieu contenu dans un nom connu plus
         long (communes, variantes, arrondissements, quartiers) est étendu à ce nom ;
    2. mot courant pris pour un lieu en début de phrase : « Billet », « Trajet », « Route » ;
       → un lieu qui n'est qu'un mot courant est retiré.
Chaque correction est mesurée : le modèle `transformer_raw` est le même sans ces corrections.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .rules import PLACES_FILE, STOP_WORDS, load_places
from .text_utils import fold, is_word

EXTRA_FILE = PLACES_FILE.parent / "extra_places_benin.txt"
CONNECTORS = {"-", "'", "’"}
COMMON_WORDS = STOP_WORDS | {"billet", "trajet", "depart", "arrivee", "itineraire", "aller", "retour", "bonjour",
                             "salut", "bonsoir", "merci", "region", "ville", "city", "town", "station", "gare",
                             "village", "maison", "marche", "carrefour", "pays", "chez", "zem", "zemidjan", "taxi",
                             "car", "abeg", "home", "market"}
# Particules du français du Bénin collées au nom : « Parakou-là », « Cotonou-ci ».
TRAILING_PARTICLES = {"la", "ci"}
MAX_WORDS = 4


@lru_cache(maxsize=1)
def known_names() -> frozenset[tuple[str, ...]]:
    names = set(load_places(PLACES_FILE))
    if EXTRA_FILE.is_file():
        names |= load_places(EXTRA_FILE)
    return frozenset(n for n in names if len(n) > 1)  # seuls les noms de plusieurs mots servent à étendre


def _words(toks, i: int, j: int) -> tuple[str, ...] | None:
    """Mots repliés de toks[i..j] si ces jetons forment un seul nom (mots reliés par espace, tiret ou apostrophe)."""
    parts = toks[i:j + 1]
    if not parts or not is_word(parts[0][0]) or not is_word(parts[-1][0]):
        return None
    if any(not is_word(t) and t not in CONNECTORS for t, _, _ in parts):
        return None
    return tuple(fold(t) for t, _, _ in parts if is_word(t))


def repair(text: str, toks, ents: list[dict]) -> list[dict]:
    """ents : [{label, start_tok, end_tok, probs}] → même liste corrigée."""
    names = known_names()
    taken = set()
    for e in ents:
        taken.update(range(e["start_tok"], e["end_tok"] + 1))
    out = []
    for e in ents:
        s, t = e["start_tok"], e["end_tok"]
        own = set(range(s, t + 1))
        # 1a. tiret au bord : on reprend le mot voisin
        if toks[s][0] in CONNECTORS and s > 0 and is_word(toks[s - 1][0]) and s - 1 not in taken:
            s -= 1
        if toks[t][0] in CONNECTORS and t + 1 < len(toks) and is_word(toks[t + 1][0]) and t + 1 not in taken \
                and fold(toks[t + 1][0]) not in TRAILING_PARTICLES:
            t += 1
        # 1c. particule finale : « Parakou-là » → « Parakou »
        while t - 2 >= s and fold(toks[t][0]) in TRAILING_PARTICLES and toks[t - 1][0] in CONNECTORS:
            t -= 2
        # 1b. extension au plus long nom connu qui contient le lieu
        best = None
        for i in range(max(0, s - 2 * MAX_WORDS), s + 1):
            for j in range(t, min(len(toks), t + 2 * MAX_WORDS + 1)):
                if any(k in taken and k not in own for k in range(i, j + 1)):
                    continue
                key = _words(toks, i, j)
                if key and key in names and (best is None or j - i > best[1] - best[0]):
                    best = (i, j)
        if best:
            s, t = best
        span_text = text[toks[s][1]:toks[t][2]]
        # 2. un mot courant n'est pas un lieu
        if fold(span_text) in COMMON_WORDS:
            continue
        out.append(dict(e, start_tok=s, end_tok=t))
    return out
