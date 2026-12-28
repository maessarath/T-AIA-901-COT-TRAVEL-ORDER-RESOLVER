"""Décodage CTC guidé par un modèle de langue de mots (KenLM). Étape 3, décision D6.

Le modèle acoustique donne, toutes les 20 ms, une probabilité pour chaque symbole. Au lieu de prendre le
meilleur symbole à chaque instant (décodage « glouton »), on garde plusieurs textes possibles en parallèle
(recherche en faisceau) et on choisit celui qui a le meilleur score :

    score = log P(audio | texte) + alpha * log P(texte) + beta * nombre de mots + oov * nombre de lettres dans les mots inconnus

- alpha : confiance dans le modèle de langue. 0 = on n'écoute que l'audio.
- beta  : bonus par mot. Sans lui, le modèle de langue préfère les textes courts, donc les mots collés.
- oov   : pénalité (négative) par LETTRE d'un mot jamais vu. Par lettre et non par mot : avec un montant fixe,
          coller toute la fin d'une phrase à un mot inconnu ne coûte plus rien, et le décodeur supprime les
          espaces (défaut trouvé au notebook 06, version 1). Trop forte, elle remplace les mots rares par des
          mots connus : c'est ainsi qu'un modèle de langue « invente ». À régler sur la validation, jamais
          sur le test.

- unk   : part du coût KenLM appliquée à un mot inconnu (1 = tout, 0 = rien). KenLM fait payer chaque mot
          inconnu très cher, quelle que soit sa longueur : deux mots inconnus de suite (souvent du français)
          coûtent alors moins cher collés que séparés. À 0, un mot inconnu ne paie que ses lettres.

Pourquoi pas pyctcdecode : il exige numpy < 2 (Kaggle a numpy 2), et il traite « mɛ. » et « mɛ » comme deux
mots différents, alors que notre modèle écrit la ponctuation. Ici, la ponctuation est ignorée par le modèle
de langue, mais gardée dans le texte.

Plusieurs langues : `MixedLM` mélange plusieurs modèles de langue (fon, français, voyage) MOT PAR MOT. Chaque mot
peut donc venir de n'importe quelle langue, sans avoir à détecter la langue de la phrase (décision D2).

Tout le texte interne est en NFD (chaque ton est un symbole séparé, D5) ; la sortie est en NFC.
"""
import math
import unicodedata

import numpy as np

LN10 = math.log(10.0)
NEG_INF = float("-inf")
PUNCT = ".,?"


def logadd(a, b):
    if a == NEG_INF:
        return b
    if b == NEG_INF:
        return a
    return a + math.log1p(math.exp(b - a)) if a > b else b + math.log1p(math.exp(a - b))


def tidy(text):
    """Nettoyage de sortie (D11) : fusionne une marque diacritique répétée, rien d'autre. Rend du NFC."""
    out = []
    for ch in unicodedata.normalize("NFD", text):
        if out and out[-1] == ch and unicodedata.category(ch) == "Mn":
            continue
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


def lm_word(word):
    """Forme d'un mot pour le modèle de langue : NFD, sans ponctuation, sans marque répétée."""
    return unicodedata.normalize("NFD", tidy(word.strip(PUNCT)))


def lm_line(text):
    """Une ligne de corpus pour lmplz. Comme les textes d'entraînement du CTC (notebook 04) : minuscules, NFD,
    seulement des lettres, des marques et l'apostrophe ; tout le reste (« ! », « - », « : ») devient une espace."""
    text = "".join(c if c.isalpha() or c == "'" or unicodedata.category(c) == "Mn" else " "
                   for c in unicodedata.normalize("NFD", text.lower()))
    return " ".join(w for w in (lm_word(w) for w in text.split()) if w)


class MixedLM:
    """P(mot) = somme des poids[k] * P_k(mot | contexte). Un modèle qui ne connaît pas le mot ne vote pas pour lui.

    models : liste de kenlm.Model ; weights : leurs poids (somme = 1). Avec un seul modèle, c'est KenLM tel quel."""

    def __init__(self, models, weights=None):
        import kenlm
        self._new = kenlm.State
        self.models = list(models)
        weights = weights or [1.0 / len(self.models)] * len(self.models)
        assert len(weights) == len(self.models) and abs(sum(weights) - 1) < 1e-6
        self.log_w = [math.log10(w) if w > 0 else NEG_INF for w in weights]

    def start(self):
        states = []
        for m in self.models:
            s = self._new()
            m.BeginSentenceWrite(s)
            states.append(s)
        return tuple(states)

    def score(self, states, word):
        """Rend (nouveaux états, log10 de la probabilité mélangée)."""
        out, known, unknown = [], [], []
        for m, w, s in zip(self.models, self.log_w, states):
            new = self._new()
            lp = w + m.BaseScore(s, word, new)
            out.append(new)
            (known if word == "</s>" or word in m else unknown).append(lp)
        terms = known if any(t > NEG_INF for t in known) else unknown
        top = max(terms)
        return tuple(out), top + math.log10(sum(10 ** (t - top) for t in terms))


class _Prefix:
    """Ce qu'on sait d'un texte partiel : mot en cours, état du modèle de langue, score hors audio."""
    __slots__ = ("last", "word", "state", "done", "total")

    def __init__(self, last, word, state, done, total):
        self.last, self.word, self.state, self.done, self.total = last, word, state, done, total


class BeamDecoder:
    def __init__(self, vocab, blank=0, space=2, unk_id=1, lm=None, words=None,
                 alpha=0.3, beta=1.0, oov=-1.0, unk=1.0, beam=32, token_min=-6.0, beam_gap=12.0):
        """vocab : dict symbole -> identifiant (vocab.json du modèle). lm : kenlm.Model, MixedLM ou None.
        words : ensemble des mots connus du modèle de langue (forme lm_word)."""
        self.chars = {i: c for c, i in vocab.items() if i not in (blank, space, unk_id)}
        self.chars[space] = " "
        self.blank, self.space = blank, space
        self.lm = lm if lm is None or isinstance(lm, MixedLM) else MixedLM([lm])
        self.alpha, self.beta, self.oov, self.unk = alpha * LN10, beta, oov, unk  # KenLM rend des log en base 10
        self.beam, self.token_min, self.beam_gap = beam, token_min, beam_gap
        self.words = words or set()
        self.starts = {w[:k] for w in self.words for k in range(1, len(w) + 1)}

    def _unknown(self, word):
        """Pénalité d'un mot inconnu : proportionnelle à son nombre de lettres (les tons ne comptent pas)."""
        return self.oov * sum(unicodedata.category(c) != "Mn" for c in word)

    def _close(self, p):
        """Le mot en cours est terminé : le modèle de langue le note. Rend (état, score)."""
        word = lm_word(p.word)
        if not word or self.lm is None:
            return p.state, p.done
        state, lp = self.lm.score(p.state, word)
        cost = self.alpha * lp
        if word not in self.words:
            cost = self.unk * cost + self._unknown(word)
        return state, p.done + cost + self.beta

    def _extend(self, p, c):
        if c == self.space:
            state, done = self._close(p)
            return _Prefix(c, "", state, done, done)
        word = p.word + self.chars[c]
        total = p.done
        if self.lm is not None:  # pénalité dès que le mot en cours ne peut plus devenir un mot connu
            w = lm_word(word)
            if w and w not in self.starts:
                total += self._unknown(w)
        return _Prefix(c, word, p.state, p.done, total)

    def decode(self, logp):
        """logp : tableau (trames, symboles) de log-probabilités. Rend le texte en NFC."""
        logp = np.asarray(logp, dtype=np.float32)
        state = self.lm.start() if self.lm is not None else None
        info = {"": _Prefix(-1, "", state, 0.0, 0.0)}
        beams = {"": (0.0, NEG_INF)}  # texte -> (score finissant par blank, score finissant par un symbole)
        for row in logp:
            keep = np.flatnonzero(row >= self.token_min)
            best = int(row.argmax())
            tokens = [int(c) for c in keep if int(c) in self.chars]
            if best in self.chars and best not in tokens:
                tokens.append(best)
            p_blank = float(row[self.blank])
            new = {}
            for text, (pb, pnb) in beams.items():
                p = info[text]
                both = logadd(pb, pnb)
                b, nb = new.get(text, (NEG_INF, NEG_INF))
                b = logadd(b, both + p_blank)
                if p.last >= 0 and pnb != NEG_INF:
                    nb = logadd(nb, pnb + float(row[p.last]))  # même symbole tenu : le texte ne change pas
                new[text] = (b, nb)
                for c in tokens:
                    base = pb if c == p.last else both  # répéter un symbole exige un blank entre les deux
                    if base == NEG_INF:
                        continue
                    longer = text + self.chars[c]
                    if longer not in info:
                        info[longer] = self._extend(p, c)
                    b2, nb2 = new.get(longer, (NEG_INF, NEG_INF))
                    new[longer] = (b2, logadd(nb2, base + float(row[c])))
            ranked = sorted(((logadd(*s) + info[t].total, t) for t, s in new.items()), reverse=True)[:self.beam]
            floor = ranked[0][0] - self.beam_gap
            beams = {t: new[t] for s, t in ranked if s >= floor}
        final = []
        for text, s in beams.items():
            state, score = self._close(info[text])
            if self.lm is not None:
                score += self.alpha * self.lm.score(state, "</s>")[1]
            final.append((logadd(*s) + score, text))
        return tidy(" ".join(max(final)[1].split()))


def greedy(logp, vocab, blank=0, space=2, unk=1):
    """Décodage glouton : le meilleur symbole à chaque trame, puis la règle CTC. Sert de référence."""
    chars = {i: c for c, i in vocab.items() if i not in (blank, space, unk)}
    chars[space] = " "
    out, prev = [], None
    for i in np.asarray(logp).argmax(-1):
        i = int(i)
        if i != prev and i != blank:
            out.append(chars.get(i, ""))
        prev = i
    return tidy(" ".join("".join(out).split()))
