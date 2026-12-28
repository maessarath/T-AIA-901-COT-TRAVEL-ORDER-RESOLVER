"""Recherche des villes par le son (étape 3, décisions D6 et D7). S'applique après le décodage, sans réentraînement.

Le problème : le modèle entend souvent bien une ville, mais l'écrit mal (« lo cosa » pour Lokossa).

La méthode, pour chaque groupe de 1 à 4 mots du texte :
1. on retrouve le morceau d'audio qui lui correspond (alignement CTC) ;
2. on demande au modèle acoustique : « ce morceau peut-il se lire comme Lokossa ? ». On compare la probabilité de la ville,
   écrite de toutes les façons plausibles (locosa, l'eau cosa…), à celle de la meilleure lecture possible du même morceau ;
3. score = différence des deux log-probabilités, divisée par le nombre de lettres. 0 = le son est exactement celui de la ville ;
   plus c'est négatif, moins ça ressemble.

La règle anti-invention (D7) : on ne remplace que si le score dépasse un seuil.
- après un mot de trajet (« aller à », « de », « xwe », « gosín »…) : seuil `with_context` ;
- ailleurs, seulement pour les noms longs, avec un seuil plus dur : `without_context`. Désactivé (`NEVER`) après réglage.
« savait » et « Savè » ont le même son : seul le contexte les sépare. Dans le doute, on garde ce que le modèle a écrit.

Les seuils viennent du notebook 09 : réglés sur FR-BJ-voyage et la validation, jamais sur le test. Dépend seulement de numpy.
"""
import itertools
import re
import unicodedata
from dataclasses import dataclass

import numpy as np

SAME_SOUND = {"c": "k", "q": "k", "ɛ": "e", "ɔ": "o", "ɖ": "d", "y": "i", "z": "s", "w": "u"}
SILENT_END = "tsxdpe"  # lettres muettes que le français ajoute en fin de mot (« savait », « pobet »)
FLOOR = -7.0           # une trame très mauvaise ne peut pas coûter plus que ça
MIN_FREE_LETTERS = 6   # sans contexte, les noms courts (Savè, Kandi, Pobè) sont trop ambigus
MAX_WORDS = 4
NEVER = 1.0            # seuil impossible à atteindre (le meilleur score est 0) : désactive un des deux cas
CONTEXT = set("a de d du pour vers depuis jusqu jusque par direction rejoindre quitter quitte visiter entre aller "
              "yi xwe gosin ɖo nu sin wa".split())


def plain(text):
    """Minuscules, sans accents ni tons."""
    text = unicodedata.normalize("NFD", text.lower().replace("’", "'"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


# --- 1. Façons plausibles d'écrire un nom -----------------------------------------------------------------------------
_O, _E, _U = [("o",), ("a", "u"), ("e", "a", "u")], [("e",), ("a", "i"), ("e", "i")], [("o", "u"), ("u",)]
_RULES = [(r"eau|au|o(?!u)|ɔ", _O), (r"ou|u|w", _U), (r"dj", [("d", "j"), ("j",), ("d", "i"), ("g",)]),
          (r"[ae][nm](?=[^aeiouɛɔy]|$)", [("a", "n"), ("e", "n"), ("u", "n")]), (r"ey|ai|ei|E|ɛ", _E), (r"e$", [(), ("e",)]),
          (r"e", _E), (r"qu|c(?![eiy])|k", [("k",), ("k", "u")]), (r"c", [("s",)]), (r"h|[^a-zɖ]", [()])]


def spellings(name):
    """Toutes les façons plausibles d'écrire `name`, en classes de sons : « Lokossa » -> l-o-k-o-s-a, l-e-a-u-k-o-s-a…"""
    # « é » et « è » se prononcent toujours ; un « e » final sans accent est muet en français.
    text = "".join("E" if c in "éèêë" else plain(c) for c in unicodedata.normalize("NFC", name.lower()))
    text = re.sub(r"([a-zɖ])\1", r"\1", text)
    options, i = [], 0
    while i < len(text):
        for pattern, choice in _RULES:
            m = re.compile(pattern).match(text, i)
            if m:
                options.append(choice)
                i = m.end()
                break
        else:
            options.append([(SAME_SOUND.get(text[i], text[i]),)])
            i += 1
    return sorted({sum(parts, ()) for parts in itertools.product(*options)})


# --- 2. Le modèle acoustique répond-il « oui, ça peut se lire comme ça » ? ---------------------------------------------
class SoundScorer:
    """Regroupe les symboles du modèle par son : c = k = q, ɔ = o… Tons, espaces et ponctuation comptent comme du silence."""

    def __init__(self, vocab):
        self.vocab = vocab
        self.classes, groups = {}, [[]]  # classe 0 = silence
        for symbol, i in vocab.items():
            if len(symbol) == 1 and symbol.isalpha() and symbol != "h":
                sound = SAME_SOUND.get(symbol, symbol)
                if sound not in self.classes:
                    self.classes[sound] = len(groups)
                    groups.append([])
                groups[self.classes[sound]].append(i)
            else:
                groups[0].append(i)
        self.groups = groups
        self.silent = [0] + [self.classes[c] for c in SILENT_END if c in self.classes]

    def frames(self, logp):
        """(trames, symboles) -> (trames, sons) : 0 pour le meilleur son de la trame, négatif pour les autres."""
        p = np.exp(np.asarray(logp, dtype=np.float32))
        sounds = np.log(np.stack([p[:, g].sum(1) for g in self.groups], 1) + 1e-12)
        return np.maximum(sounds - sounds.max(1, keepdims=True), FLOOR)

    def encode(self, variants):
        """Liste de façons d'écrire -> tableau d'identifiants (complété par -1) et longueurs."""
        ids = np.full((len(variants), max(map(len, variants))), -1)
        for k, v in enumerate(variants):
            ids[k, :len(v)] = [self.classes[c] for c in v]
        return ids, np.array([len(v) for v in variants])

    def score(self, frames, ids, lengths):
        """Score par lettre de chaque façon d'écrire (une ligne de `ids`) pour ce morceau d'audio (algorithme de Viterbi)."""
        n, width = ids.shape
        if len(frames) < 2:
            return np.full(n, FLOOR)
        rows = np.arange(n)
        same = np.zeros_like(ids, dtype=bool)
        same[:, 1:] = ids[:, 1:] == ids[:, :-1]
        letters = np.full((n, width), -np.inf)      # le chemin finit sur la lettre i
        gaps = np.full((n, width + 1), -np.inf)     # le chemin finit sur le silence avant la lettre i
        gaps[:, 0] = 0.0
        for row in frames:
            emit = np.where(ids >= 0, row[ids], -np.inf)
            previous = np.full((n, width), -np.inf)
            previous[:, 1:] = np.where(same[:, 1:], -np.inf, letters[:, :-1])
            # tenir la lettre, venir du silence d'avant, doubler la lettre (« ss »), ou enchaîner depuis la précédente
            new_letters = emit + np.maximum.reduce([letters, gaps[:, :-1], gaps[:, 1:], previous])
            new_gaps = gaps.copy()
            new_gaps[:, 1:] = np.maximum(gaps[:, 1:], letters)
            silence = np.full((n, width + 1), row[0])
            silence[rows, lengths] = row[self.silent].max()  # après la dernière lettre, une lettre muette est permise
            letters, gaps = new_letters, new_gaps + silence
        end = np.maximum(letters[rows, lengths - 1], gaps[rows, lengths])
        return end / lengths


# --- 3. Où est chaque mot dans l'audio ? ------------------------------------------------------------------------------
def align(logp, ids, blank=0):
    """Alignement CTC du texte sur l'audio. Rend (première trame, dernière trame) de chaque symbole, ou None si impossible."""
    logp, states = np.asarray(logp, dtype=np.float32), np.full(2 * len(ids) + 1, blank)
    states[1::2] = ids
    T, S = len(logp), len(states)
    skip = np.zeros(S, dtype=bool)
    skip[3::2] = states[3::2] != states[1:-2:2]
    score = np.full(S, -np.inf)
    score[:2] = logp[0, states[:2]]
    back = np.zeros((T, S), dtype=np.int8)
    for t in range(1, T):
        one = np.concatenate([[-np.inf], score[:-1]])
        two = np.where(skip, np.concatenate([[-np.inf, -np.inf], score[:-2]]), -np.inf)
        options = np.stack([score, one, two])
        back[t] = options.argmax(0)
        score = options.max(0) + logp[t, states]
    s = S - 1 if score[-1] >= score[-2] else S - 2
    if not np.isfinite(score[s]):
        return None
    spans = [[None, None] for _ in ids]
    for t in range(T - 1, -1, -1):
        if s % 2:
            spans[s // 2][0] = t
            if spans[s // 2][1] is None:
                spans[s // 2][1] = t
        s -= int(back[t, s])
    return spans


@dataclass
class Candidate:
    first: int      # premier mot du groupe
    last: int       # dernier mot du groupe
    city: str       # nom officiel
    form: str       # nom à écrire (officiel ou alias)
    score: float    # 0 = son identique
    letters: int
    context: bool   # suit un mot de trajet


class CityFinder:
    def __init__(self, vocab, cities, with_context=-0.6, without_context=NEVER, blank=0):
        """vocab : symbole -> identifiant. cities : liste de listes [nom officiel, alias, alias…]."""
        self.vocab, self.blank = vocab, blank
        self.with_context, self.without_context = with_context, without_context
        self.sounds = SoundScorer(vocab)
        self.forms, seen, variants_of = [], set(), []  # variants_of : numéro du nom de chaque façon d'écrire
        everything = []
        for forms in cities:
            accents = lambda f: len(unicodedata.normalize("NFD", f))
            for form in forms:
                variants = tuple(spellings(form))
                if any(plain(f) == plain(form) and accents(f) > accents(form) for f in forms):
                    continue  # « Save » n'ajoute rien à « Savè », ni « Glexwe » à « Glexwé »
                if variants not in seen and plain(form) not in seen:
                    seen |= {variants, plain(form)}
                    variants = [v for v in variants if v and all(c in self.sounds.classes for c in v)]
                    variants_of += [len(self.forms)] * len(variants)
                    everything += variants
                    self.forms.append((forms[0], form, min(map(len, variants))))
        self.ids, self.lengths = self.sounds.encode(everything)
        self.variants_of = np.array(variants_of)
        self.shortest = np.array([f[2] for f in self.forms])
        self.exact = {tuple(self._split(form)): forms[0] for forms in cities for form in forms}

    @staticmethod
    def _split(text):
        return [plain(m.group()).strip(".,?!;:") for m in re.finditer(r"[^\s'’\-]+", text)]

    def _known(self, words):
        """Mots qui forment déjà une ville bien écrite : on n'y touche pas."""
        done = set()
        for size in range(MAX_WORDS, 0, -1):
            for i in range(len(words) - size + 1):
                group = set(range(i, i + size))
                if tuple(words[i:i + size]) in self.exact and not group & done:
                    done |= group
        return done

    def candidates(self, logp, text, worst=-2.5, everywhere=True):
        """Tous les remplacements possibles dont le score dépasse `worst`. Le choix se fait dans `choose`.
        everywhere=False : seulement après un mot de trajet, bien plus rapide."""
        text = unicodedata.normalize("NFC", text)
        tokens = list(re.finditer(r"[^\s'’\-]+", text))
        words = self._split(text)
        known = self._known(words)
        # texte -> symboles du modèle, en gardant le numéro du mot de chaque symbole
        ids, owner, position = [], [], 0
        for k, m in enumerate(tokens):
            between = text[position:m.start()].replace("’", "'").replace("-", " ")
            for c in re.sub(r"\s+", "|", between if ids else ""):
                if c in self.vocab:
                    ids.append(self.vocab[c]); owner.append(-1)
            for c in unicodedata.normalize("NFD", m.group().lower()):
                if c in self.vocab:
                    ids.append(self.vocab[c]); owner.append(k)
            position = m.end()
        spans = align(logp, ids, self.blank) if ids else None
        if spans is None:
            return []
        start, end = {}, {}
        for (a, b), k in zip(spans, owner):
            if k >= 0:
                start.setdefault(k, a)
                end[k] = b
        if len(start) < len(tokens):  # un « mot » sans aucun symbole connu (chiffre…) : on ne prend pas de risque
            return []
        frames, out = self.sounds.frames(logp), []
        for i in range(len(tokens)):
            # une ponctuation entre les deux coupe le lien : « … a ? Quand » n'est pas « à Kandi »
            context = i > 0 and words[i - 1] in CONTEXT and tokens[i - 1].group()[-1] not in ".,?!;:"
            if not (context or everywhere):
                continue
            for j in range(i, min(len(tokens), i + MAX_WORDS)):
                if j in known:
                    break
                a = end[i - 1] + 1 if i else 0
                b = start[j + 1] if j + 1 < len(tokens) else len(frames)
                size = sum(c.isalpha() for w in words[i:j + 1] for c in w)
                possible = (size >= 0.5 * self.shortest) & (size <= 2.2 * self.shortest)
                possible &= context | (self.shortest >= MIN_FREE_LETTERS)
                rows = np.flatnonzero(possible[self.variants_of])
                if not len(rows):
                    continue
                scores = self.sounds.score(frames[a:b], self.ids[rows], self.lengths[rows])
                for f in np.flatnonzero(possible):
                    s = float(scores[self.variants_of[rows] == f].max())
                    if s >= worst:
                        out.append(Candidate(i, j, self.forms[f][0], self.forms[f][1], s, self.forms[f][2], context))
        return out

    def choose(self, candidates, with_context=None, without_context=None):
        """Garde les candidats au-dessus du seuil, sans chevauchement : la meilleure combinaison de gains."""
        with_context = self.with_context if with_context is None else with_context
        without_context = self.without_context if without_context is None else without_context
        kept = []
        for c in candidates:
            limits = [with_context] if c.context else []
            limits += [without_context] if c.letters >= MIN_FREE_LETTERS else []
            if limits and c.score >= min(limits):
                # à score égal, le nom le plus long gagne, puis le groupe qui avale le moins de mots
                kept.append(((c.score - min(limits) + 0.05) * c.letters - 0.02 * (c.last - c.first), c))
        chosen = []
        for _, c in sorted(kept, key=lambda x: -x[0]):
            if all(c.last < o.first or c.first > o.last for o in chosen):
                chosen.append(c)
        return sorted(chosen, key=lambda c: c.first)

    @staticmethod
    def rewrite(text, chosen):
        """Écrit les villes choisies dans le texte ; la ponctuation autour est gardée."""
        text = unicodedata.normalize("NFC", text)
        tokens = list(re.finditer(r"[^\s'’\-]+", text))
        for c in reversed(chosen):
            a, b = tokens[c.first].start(), tokens[c.last].end()
            tail = re.search(r"[.,?!;:]*$", text[a:b]).group()
            text = text[:a] + c.form + tail + text[b:]
        return text

    def __call__(self, logp, text):
        """Rend (texte, villes remplacées)."""
        chosen = self.choose(self.candidates(logp, text, worst=min(self.with_context, self.without_context),
                                             everywhere=self.without_context < NEVER))
        return self.rewrite(text, chosen), chosen
