"""Extracteur à base de règles : la référence du benchmark.

1. Repère les villes avec la liste des lieux du Bénin (et, à défaut, un mot
   en majuscule placé juste après « from », « to »…).
2. Donne un rôle à chaque ville d'après les mots qui la précèdent
   (« from » → départ, « to » → destination, « via » → étape).
3. Les villes sans indice comblent les places libres, dans l'ordre :
   d'abord le départ, puis la destination (« ticket Cotonou Parakou »).

Le module lit du texte anglais (translation_en.text). Quelques indices français
(« de », « depuis », « à », « vers ») sont aussi reconnus : tant que la traduction
est factice, le texte français arrive tel quel, et une traduction partielle peut
laisser passer ces mots.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .text_utils import fold, is_word, tokenize

PLACES_FILE = Path(__file__).parent / "resources" / "communes_benin.txt"

DEP, ARR, VIA = "DEP", "ARR", "VIA"

# Villes du Bénin qui sont aussi des mots anglais ou des prénoms (forme repliée) :
# Comè → « come », Savé → « save », Covè → « cove », Nikki, Zè.
# Elles ne sont retenues que si un indice de rôle les précède.
AMBIGUOUS = {"come", "save", "cove", "nikki", "ze"}

# Indices de rôle : suite de mots (forme repliée) placée juste avant la ville.
_CUES = {
    DEP: [
        "from", "leaving", "leave", "leaves", "departing", "depart", "departure",
        "out of", "starting in", "starting at", "start in", "start at",
        "i am in", "i m in", "im in", "i am at", "i m at", "currently in", "currently at",
        "live in", "living in", "based in", "we are in", "we re in", "now in", "still in",
        # français
        "de", "d", "du", "depuis", "partant de", "en partant de", "au depart de",
        # français du Bénin, pidgin de la sous-région, artefacts de traduction automatique
        "suis sur", "je suis sur", "on est a", "suis ici a", "dey", "i dey", "since", "at the departure of",
    ],
    ARR: [
        "to", "towards", "toward", "for", "into", "reach", "reaching", "destination",
        "visit", "visiting", "arrive in", "arrive at", "arriving in", "arriving at",
        "arrival in", "end up in",
        # français (« à » n'est un indice qu'écrit avec son accent : « a » est un mot anglais)
        "à", "vers", "pour", "jusqu à",
        # français du Bénin (« monter sur Parakou »), pidgin (« I wan go Parakou »)
        "monte sur", "descends sur", "descend sur", "vais sur", "rentre sur", "go", "wan go", "carry me go",
        "fit reach",
    ],
    VIA: [
        "via", "through", "passing by", "by way of", "stopping in", "stopping at",
        "stop in", "stop at", "stopover in", "stopover at",
        # français
        "en passant par", "par",
    ],
}
CUES = sorted(
    ((tuple(cue.split()), role) for role, cues in _CUES.items() for cue in cues),
    key=lambda item: -len(item[0]),
)
# Indices trop vagues pour accepter un nom inconnu (« visit my friend Albert »).
WEAK_CUES = {("visit",), ("visiting",)}

# Mots ignorés entre l'indice et la ville : « from the city of Cotonou ».
FILLERS = {"the", "city", "town", "of", "downtown", ":", "-"}
CONNECTORS = {"-", "'", "’"}
# Mots qui relient les éléments d'une énumération de lieux.
LIST_LINKS = {",", "and", "et", "then", "puis", "ensuite", "&", "finally", "enfin", "also", "aussi", "plus"}
SENTENCE_END = {".", "!", "?"}
NOT_PLACES = {
    "i", "benin", "hello", "hi", "please", "thanks",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december",
}
# Mots qui ne peuvent ni commencer ni prolonger un nom de ville inconnu (« From », « To »…).
STOP_WORDS = NOT_PLACES | FILLERS | {w for cue, _ in CUES for w in cue} | {
    "we", "my", "is", "can", "could", "how", "what", "where", "route", "ticket", "train",
    "bus", "going", "good", "morning", "tomorrow", "tonight", "and",
    # français
    "je", "j", "nous", "bonjour", "merci", "demain", "matin", "soir", "aller", "voudrais", "veux",
}


def _cue_form(token: str) -> str:
    """Forme d'un mot pour la recherche d'indices : repliée, sauf « à » qui garde son accent."""
    return token.lower() if token.lower() == "à" else (fold(token) or token)


@dataclass
class Candidate:
    start_tok: int
    end_tok: int  # exclu
    text: str
    start: int
    end: int
    kind: str  # known, ambiguous, unknown
    role: str | None = None
    cue: tuple = field(default=())


def load_places(path: Path = PLACES_FILE) -> set[tuple[str, ...]]:
    """Charge les noms de lieux sous forme de suites de mots repliés, avec un alias collé (N'Dali → ndali)."""
    keys = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = tuple(fold(line).split())
        keys.add(parts)
        if len(parts) > 1:
            keys.add(("".join(parts),))
    return keys


class RuleExtractor:
    name = "rules"

    def __init__(self, places_file: Path = PLACES_FILE):
        self.places = load_places(places_file)
        self.max_len = max(len(key) for key in self.places)

    # API commune à tous les extracteurs du benchmark
    def extract(self, text: str) -> dict:
        text = unicodedata.normalize("NFC", text)
        toks = tokenize(text)
        kept, prev_end = [], 0
        for cand in self._candidates(text, toks):
            # la fenêtre d'indices s'arrête à la dernière ville retenue
            cand.role, cand.cue = self._role(toks, prev_end, cand.start_tok)
            if cand.role is None and kept and kept[-1].role in (VIA, ARR) \
                    and self._list_link(toks, kept[-1].end_tok, cand.start_tok):
                # énumération : « en passant par Pobè et Sakété », « via Bohicon, Dassa et Savè »
                cand.role, cand.cue = kept[-1].role, ("list",)
            if self._accept(cand, toks):
                kept.append(cand)
                prev_end = cand.end_tok
        return self._assign(kept)

    # 1. Repérage des villes
    def _chain(self, toks, i, limit, only_capitalized=False):
        """Indices des mots enchaînés à partir de i (espaces, tirets ou apostrophes entre eux)."""
        parts, k = [i], i + 1
        while len(parts) < limit and k < len(toks):
            nxt = k + 1 if toks[k][0] in CONNECTORS else k
            if nxt >= len(toks) or not is_word(toks[nxt][0]):
                break
            if only_capitalized and (not toks[nxt][0][0].isupper()
                                     or fold(toks[nxt][0]) in STOP_WORDS
                                     or self._known_at(toks, nxt)):
                break
            parts.append(nxt)
            k = nxt + 1
        return parts

    def _known_at(self, toks, i):
        """Plus long nom de la liste commençant au mot i : (dernier mot, type) ou None."""
        if not is_word(toks[i][0]):
            return None
        parts = self._chain(toks, i, self.max_len)
        for size in range(len(parts), 0, -1):
            key = tuple(fold(toks[p][0]) for p in parts[:size])
            if key in self.places:
                surface = toks[i][0]
                # « Comè » accentué est sûr ; « come » sans accent peut être le verbe.
                ambiguous = size == 1 and key[0] in AMBIGUOUS and fold(surface) == surface.lower()
                return parts[size - 1], "ambiguous" if ambiguous else "known"
        return None

    def _candidates(self, text, toks):
        cands, i = [], 0
        while i < len(toks):
            word = toks[i][0]
            if not is_word(word):
                i += 1
                continue
            match = self._known_at(toks, i)
            if match is None and word[0].isupper() and fold(word) not in STOP_WORDS:
                last = self._chain(toks, i, 4, only_capitalized=True)[-1]
                match = (last, "unknown")
            if match is None:
                i += 1
                continue
            last, kind = match
            start, end = toks[i][1], toks[last][2]
            cands.append(Candidate(i, last + 1, text[start:end], start, end, kind))
            i = last + 1
        return cands

    # 2. Rôle d'après les mots qui précèdent
    @staticmethod
    def _list_link(toks, lo, i) -> bool:
        """Vrai si seuls des mots de liaison d'énumération séparent deux lieux."""
        between = [fold(t) or t for t, _, _ in toks[lo:i]]
        return bool(between) and all(w in LIST_LINKS for w in between)

    @staticmethod
    def _role(toks, lo, i):
        window = [_cue_form(t) for t, _, _ in toks[max(lo, i - 6):i] if t not in ("'", "’")]
        while window:
            for cue, role in CUES:
                if tuple(window[-len(cue):]) == cue:
                    return role, cue
            if window[-1] in FILLERS:
                window.pop()
                continue
            break
        return None, ()

    @staticmethod
    def _sentence_initial(toks, i):
        before = [t for t, _, _ in toks[:i] if is_word(t) or t in SENTENCE_END]
        return not before or before[-1] in SENTENCE_END

    def _accept(self, cand, toks):
        if cand.kind == "known":
            return True
        if cand.role is None:
            return False
        if cand.kind == "ambiguous":
            # « I want to come to … » : « come » après « to » est un verbe, sauf s'il porte une majuscule.
            return not (cand.cue == ("to",) and not cand.text[0].isupper())
        return (
            cand.cue not in WEAK_CUES
            and not self._sentence_initial(toks, cand.start_tok)
            and fold(cand.text) not in NOT_PLACES
        )

    # 3. Attribution des places
    @staticmethod
    def _assign(kept):
        deps = [c for c in kept if c.role == DEP]
        arrs = [c for c in kept if c.role == ARR]
        departure = deps[0] if deps else None
        destination = arrs[-1] if arrs else None
        via = [c for c in kept if c.role == VIA] + arrs[:-1]
        for cand in (c for c in kept if c.role is None):
            if departure is None:
                departure = cand
            elif destination is None:
                destination = cand
        via.sort(key=lambda c: c.start)
        roles = {id(departure): DEP, id(destination): ARR, **{id(c): VIA for c in via}}
        return {
            "departure": departure.text if departure else None,
            "destination": destination.text if destination else None,
            "via": [c.text for c in via],
            "spans": [
                {"text": c.text, "start": c.start, "end": c.end, "label": roles[id(c)]}
                for c in kept if id(c) in roles
            ],
        }
