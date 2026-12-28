"""Évaluation et calibrage de l'étape 7 (normalisation), pour un niveau du référentiel.

    python -m pipeline.normalization.evaluate                     # niveau de TOR_PLACE_LEVEL (commune par défaut)
    python -m pipeline.normalization.evaluate --level quartier    # autre niveau
    python -m pipeline.normalization.evaluate --calibrate         # choix des seuils sur la partie calibrage
    python -m pipeline.normalization.evaluate --dump jeu.csv      # écrit le jeu généré (brut, attendu, catégorie, partie)
    python -m pipeline.normalization.evaluate --errors            # liste les erreurs de la partie test

Génération du jeu (graine fixe, donc reproductible), à partir des lieux reconnus au niveau choisi :
    forme        casse, accents retirés, tiret remplacé par une espace     attendu : le lieu
    collé        tiret supprimé (« PortoNovo »)                             attendu : le lieu
    faute_1      1 opération au hasard (suppression, insertion,             attendu : le lieu
                 remplacement, échange de deux voisines)
    faute_2      2 opérations au hasard                                     attendu : le lieu
    phonétique   variantes d'orthographe courantes (c/k, ou/w, dj/j…)      attendu : le lieu
    partiel      un mot propre à un seul lieu (« Calavi »)                  attendu : le lieu
    hors_niveau  noms d'un niveau plus fin que le niveau choisi, tels       attendu : aucun lieu
                 quels (sauf au niveau commune : catégorie quartier) et avec 1 faute
    hors_benin   villes hors du Bénin, tels quels et avec 1 faute           attendu : aucun lieu
                 CONTRÔLE : affiché, mais exclu du calibrage (la v1 ne traite que le Bénin)
    quartier     noms d'arrondissement et de quartier, au niveau commune     attendu : leur commune
    repère       lieux-repères : casse, accents, 1 et 2 fautes               attendu : le repère
    refusé       toutes les variantes ci-dessus d'un lieu d'un niveau       attendu : aucun lieu
                 refusé (départements, par défaut) : ni le lieu, ni une commune proche (« Coufo » -> Toffo)

Exclusions, toutes deux mesurées par les tests unitaires plutôt que par le jeu :
    - les noms homonymes (« ZONGO », 11 quartiers) : la bonne réponse est une question, pas un lieu ;
    - une variante générée qui tombe exactement sur le nom d'un autre lieu : indiscernable par construction.

Aux niveaux arrondissement et quartier, l'index compte des milliers de noms : on tire un échantillon de lieux
par niveau (SAMPLE_PER_LEVEL), sinon l'évaluation prend des heures.

Séparation : par lieu (toutes les variantes d'un lieu sont du même côté), un tiers des lieux en test.
Sinon les variantes d'un même lieu se retrouvent des deux côtés et les seuils paraissent meilleurs
qu'ils ne sont.
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import sys
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass

import pipeline.normalization as normalization
from pipeline import referential
from pipeline.normalization import matcher, places

SEED = 901
TEST_SHARE = 1 / 3
TYPOS_1, TYPOS_2 = 4, 3   # variantes par nom
SAMPLE_PER_LEVEL = 60     # lieux tirés par niveau, aux niveaux arrondissement et quartier
SAMPLE_OUT_OF_LEVEL = 100  # noms d'un niveau plus fin, pour hors_niveau
FINE_LEVELS = ("arrondissement", "quartier")

# Calibrage : on accepte au plus 1 % de fausses corrections (mauvais lieu renvoyé sans prévenir),
# puis on maximise l'exactitude. Une fausse correction envoie l'usager au mauvais endroit ; un rejet
# lui demande seulement de reformuler.
MAX_FALSE_CORRECTIONS = 0.01
GRID_HIGH = [0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
GRID_MARGIN = [0.0, 0.05, 0.10, 0.15, 0.20]
GRID_LOW = [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]
CONTROL = "hors_benin"

# Villes hors Bénin (Togo, Nigeria, Niger, Burkina Faso, Ghana, autres). Catégorie de contrôle.
OUTSIDE_BENIN = ["Lomé", "Kara", "Sokodé", "Kandé", "Aného", "Atakpamé", "Kpalimé", "Dapaong", "Lagos", "Abuja",
                 "Kano", "Ibadan", "Ilorin", "Badagry", "Abeokuta", "Niamey", "Dosso", "Gaya", "Ouagadougou",
                 "Accra", "Kumasi", "Tamale", "Abidjan", "Dakar", "Bamako", "Lyon", "Paris", "Marseille"]

PHONETIC = [("c", "k"), ("k", "c"), ("ou", "w"), ("w", "ou"), ("ou", "u"), ("dj", "j"), ("gb", "b"),
            ("x", "h"), ("ss", "s"), ("ll", "l"), ("nn", "n"), ("tt", "t"), ("é", "ai"), ("è", "ai"), ("o", "au")]
LETTERS = "abcdefghijklmnopqrstuvwxyz"


@dataclass(frozen=True)
class Example:
    raw: str
    expected: str | None  # libellé attendu, None si le lieu doit être rejeté
    category: str
    group: str            # lieu d'origine, sert à la séparation calibrage / test


# ---------------------------------------------------------------------- génération
def generate(level: str, accept_departments: bool = False, seed: int = SEED) -> list[Example]:
    rng = random.Random(seed)
    index = matcher.default_index(level, accept_departments)
    reachable = _reachable_places(index)
    word_owners = Counter(w for _, w in {(f.name, w) for f in index.forms for w in f.words})  # lieux par mot
    examples: list[Example] = []
    for forms in _sample(reachable, level, rng):
        label, place_id = forms[0].name, forms[0].place_id
        refused = forms[0].level in index.refused
        for form in forms:
            text = form.text
            variants = [(raw, "forme") for raw in sorted(_surface(text))]
            if "-" in text:
                variants.append((text.replace("-", ""), "collé"))
            for n_ops, count in ((1, TYPOS_1), (2, TYPOS_2)):
                variants += [(raw, f"faute_{n_ops}") for raw in _typos(text, n_ops, count, rng)]
            variants += [(raw, "phonétique") for raw in _phonetic(text)]
            words = form.key.split()
            for word in words if len(words) > 1 else []:
                if len(word) >= 3 and word not in index.by_key and word_owners[word] == 1:
                    variants.append((word.capitalize(), "partiel"))
            for raw, category in variants:
                if _names_another_place(raw, label, index):
                    continue
                if refused:
                    examples.append(Example(raw, None, "refusé", place_id))
                else:
                    examples.append(Example(raw, label, category, place_id))

    finer = [p for p in places.load("quartier") if p.rank > places.LEVELS.index(level)
             and referential.key(p.name) not in index.by_key]
    for p in rng.sample(finer, min(SAMPLE_OUT_OF_LEVEL, len(finer))):
        for raw in {p.name, *_typos(p.name, 1, 1, rng)}:
            if _names_another_place(raw, None, index):
                continue
            if raw == p.name and index.finer:  # homonyme entre communes : la bonne réponse est une question
                if len({x.parent.id for x in index.finer[referential.key(raw)]}) == 1:
                    label = f"{places.display_name(p.name)} ({p.commune})"
                    examples.append(Example(raw, label, "quartier", p.id))
            else:
                examples.append(Example(raw, None, "hors_niveau", p.id))
    for text in OUTSIDE_BENIN:
        for raw in {text, _strip_accents(text).lower(), *_typos(text, 1, 1, rng)}:
            examples.append(Example(raw, None, CONTROL, text))
    # Tirage à part : ajouter un repère ne change pas les autres exemples du jeu.
    rng = random.Random(seed)
    for group in index.landmarks.values():
        for landmark in group if len(group) == 1 else []:  # homonyme : la bonne réponse est une question
            for raw in [*sorted(_surface(landmark.name)), *_typos(landmark.name, 1, TYPOS_1, rng),
                        *_typos(landmark.name, 2, TYPOS_2, rng)]:
                if referential.key(raw) not in index.by_key and not _names_another_place(raw, landmark.label, index):
                    examples.append(Example(raw, landmark.label, "repère", landmark.id))
    return _dedupe(examples)


def split(examples: list[Example], seed: int = SEED) -> tuple[list[Example], list[Example]]:
    """Calibrage / test, par groupe (lieu d'origine), catégorie par catégorie de réponse attendue."""
    test_groups: set[str] = set()
    rng = random.Random(seed)
    kinds = ("positive", "hors_niveau", "refusé", CONTROL)
    for kind in kinds:
        groups = sorted({e.group for e in examples if _kind(e) == kind})
        rng.shuffle(groups)
        test_groups.update(groups[:round(len(groups) * TEST_SHARE)])
    calib = [e for e in examples if e.group not in test_groups]
    test = [e for e in examples if e.group in test_groups]
    return calib, test


def _kind(e: Example) -> str:
    return "positive" if e.expected is not None else e.category


def _reachable_places(index: matcher.Index) -> list[tuple[matcher.Form, ...]]:
    """Formes de chaque lieu atteignable par son nom exact, sans homonyme au même niveau."""
    by_place: dict[str, list[matcher.Form]] = {}
    for f in index.forms:
        by_place.setdefault(f.place_id, []).append(f)
    return [tuple(forms) for forms in by_place.values()
            if all(len({g.place_id for g in index.by_key[f.key]}) == 1 for f in forms)]


def _sample(reachable: list[tuple[matcher.Form, ...]], level: str, rng: random.Random):
    if level not in FINE_LEVELS:
        return reachable
    chosen = []
    for lvl in places.LEVELS:
        pool = [forms for forms in reachable if forms[0].level == lvl]
        chosen += rng.sample(pool, min(SAMPLE_PER_LEVEL, len(pool)))
    return chosen


def _names_another_place(raw: str, label: str | None, index: matcher.Index) -> bool:
    k = referential.key(raw)
    names = [f.name for f in index.by_key.get(k, ())] + [x.label for x in index.landmarks.get(k, ())]
    return any(name != label for name in names)


def _surface(text: str) -> set[str]:
    bare = _strip_accents(text)
    return {text, text.lower(), text.upper(), bare, bare.lower(), text.replace("-", " ")}


def _typos(text: str, n_ops: int, count: int, rng: random.Random) -> list[str]:
    original = referential.key(text)
    found: list[str] = []
    for _ in range(count * 20):
        word = text.lower()
        for _ in range(n_ops):
            word = _one_typo(word, rng)
        if referential.key(word) and referential.key(word) != original and word not in found:
            found.append(word)
        if len(found) == count:
            break
    return found


def _one_typo(word: str, rng: random.Random) -> str:
    letters = [i for i, c in enumerate(word) if c.isalpha()]
    if not letters:
        return word
    i = rng.choice(letters)
    op = rng.choice(("delete", "insert", "replace", "swap"))
    if op == "delete" and len(letters) > 2:
        return word[:i] + word[i + 1:]
    if op == "insert":
        return word[:i] + rng.choice(LETTERS) + word[i:]
    if op == "swap" and i + 1 < len(word) and word[i + 1].isalpha():
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    return word[:i] + rng.choice(LETTERS.replace(word[i], "")) + word[i + 1:]


def _phonetic(text: str) -> list[str]:
    word = text.lower()
    variants = {word.replace(old, new, 1) for old, new in PHONETIC if old in word}
    return sorted(v for v in variants if referential.key(v) != referential.key(text))


def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _dedupe(examples: list[Example]) -> list[Example]:
    seen: dict[str, Example] = {}
    for e in examples:
        seen.setdefault(e.raw, e)  # même chaîne générée deux fois : on garde la première étiquette
    return list(seen.values())


# ---------------------------------------------------------------------- évaluation
@dataclass
class Scores:
    n: int = 0
    correct: int = 0           # bon lieu, ou rejet d'un lieu à rejeter
    false_corrections: int = 0  # un lieu est renvoyé, mais ce n'est pas le bon
    rejected: int = 0          # aucun lieu renvoyé, aucune question (UNKNOWN_PLACE)
    questions: int = 0         # désambiguïsation activée : question posée
    useful_questions: int = 0  # le bon lieu fait partie des candidats proposés

    def rate(self, value: int) -> float:
        return value / self.n if self.n else 0.0

    def add(self, other: "Scores") -> None:
        for k in vars(self):
            setattr(self, k, getattr(self, k) + getattr(other, k))


def outcome(m: matcher.Match, expected: str | None, disambiguation: bool) -> Scores:
    s = Scores(n=1)
    if m.resolved:
        if (m.precise_place.label if m.precise_place else m.name) == expected:
            s.correct = 1
        else:
            s.false_corrections = 1
    elif m.ambiguous and disambiguation:
        s.questions = 1
        s.useful_questions = int(expected in m.candidates)
    else:
        s.rejected = 1
        s.correct = int(expected is None)
    return s


def run_matches(examples: list[Example], index: matcher.Index, **thresholds) -> tuple[list, list[float]]:
    """Un appel à match() par exemple, et sa durée en µs (index déjà construit, comme en production)."""
    matches, times = [], []
    for e in examples:
        start = time.perf_counter_ns()
        matches.append(matcher.match(e.raw, index, **thresholds))
        times.append((time.perf_counter_ns() - start) / 1000)
    return matches, times


def scores(examples: list[Example], matches: list, disambiguation: bool) -> tuple[Scores, Scores, dict]:
    """(total du périmètre Bénin, contrôle hors Bénin, détail par catégorie)."""
    total, control, by_category = Scores(), Scores(), {}
    for e, m in zip(examples, matches):
        s = outcome(m, e.expected, disambiguation)
        (control if e.category == CONTROL else total).add(s)
        by_category.setdefault(e.category, Scores()).add(s)
    return total, control, by_category


# ---------------------------------------------------------------------- calibrage
def calibrate(examples: list[Example], index: matcher.Index) -> dict:
    """Recherche sur grille, hors contrôle. Les scores sont calculés une fois, puis chaque réglage ne refait
    que la décision."""
    floor = min(min(GRID_LOW), min(GRID_HIGH) - max(GRID_MARGIN))  # assez bas pour tous les réglages
    prepared = []
    for e in examples:
        if e.category == CONTROL:
            continue
        term = referential.key(e.raw)
        early = matcher.exact_or_partial(e.raw, term, index) if term else matcher.Match(e.raw)
        prepared.append((e, early, None if early else matcher.fuzzy_scores(term, index, floor),
                         None if early else matcher.landmark_scores(term, index, matcher.LANDMARK_MIN)))

    def run(high, low, margin, disambiguation):
        total = Scores()
        for e, early, scored, landmarks in prepared:
            m = early or matcher.prefer_landmark(
                e.raw, matcher.decide(e.raw, scored, high, low, margin, index.refused), scored, landmarks)
            total.add(outcome(m, e.expected, disambiguation))
        return total

    # 1) Seuil haut et marge, désambiguïsation désactivée (comportement du cadrage v1.0).
    best = None
    for high in GRID_HIGH:
        for margin in GRID_MARGIN:
            s = run(high, min(GRID_LOW), margin, False)  # sans question, le seuil bas ne change rien
            if s.rate(s.false_corrections) > MAX_FALSE_CORRECTIONS:
                continue
            rank = (s.rate(s.correct), margin, high)  # à égalité : la marge puis le seuil les plus prudents
            if best is None or rank > best[0]:
                best = (rank, high, margin, s)
    _, high, margin, s_off = best
    # 2) Seuil bas, désambiguïsation activée : plus de questions utiles que de questions inutiles.
    best_low = None
    for low in [x for x in GRID_LOW if x <= high]:
        s = run(high, low, margin, True)
        useless = s.questions - s.useful_questions
        rank = (s.useful_questions - useless, low)
        if best_low is None or rank > best_low[0]:
            best_low = (rank, low, s)
    _, low, s_on = best_low
    return {"high": high, "low": low, "margin": margin, "off": s_off, "on": s_on}


# ---------------------------------------------------------------------- affichage
def _row(label: str, s: Scores, disambiguation: bool) -> str:
    cells = [label, str(s.n), f"{s.rate(s.correct):.1%}", f"{s.rate(s.false_corrections):.1%}",
             f"{s.rate(s.rejected):.1%}"]
    if disambiguation:
        useful = s.useful_questions / s.questions if s.questions else 0.0
        cells += [f"{s.rate(s.questions):.1%}", f"{useful:.0%}"]
    return "| " + " | ".join(cells) + " |"


def report(title: str, examples: list[Example], matches: list) -> None:
    for disambiguation in (False, True):
        total, control, by_category = scores(examples, matches, disambiguation)
        mode = "activée" if disambiguation else "désactivée (cadrage v1.0)"
        print(f"\n### {title} · désambiguïsation {mode}\n")
        header = ["Catégorie", "N", "Exactitude", "Fausses corrections", "Rejets"]
        if disambiguation:
            header += ["Questions", "Questions utiles"]
        print("| " + " | ".join(header) + " |")
        print("|" + "---|" * len(header))
        for category in sorted(c for c in by_category if c != CONTROL):
            print(_row(category, by_category[category], disambiguation))
        print(_row("**total Bénin**", total, disambiguation))
        if control.n:
            print(_row(f"*{CONTROL} (contrôle)*", control, disambiguation))


def summary(examples: list[Example], index: matcher.Index, thresholds: dict) -> list:
    """Avant / après correction approchée, et Levenshtein contre Damerau (OSA), sur la partie test.

    Renvoie les correspondances de la variante retenue, pour le détail par catégorie.
    """
    no_fuzzy = {"high": 1.01, "low": 1.01, "margin": 0.0, "landmark_min": 1.01}
    variants = [("Sans correction approchée (avant)", no_fuzzy, True),
                ("Levenshtein", thresholds, False),
                ("Damerau (OSA), retenue", thresholds, True)]
    print("\n### Test · synthèse (périmètre Bénin, hors contrôle)\n")
    print("| Variante | Exactitude | Fausses corrections | Rejets | Questions* | Questions utiles* "
          "| Latence moyenne | p95 | Contrôle hors Bénin : fausses corrections |")
    print("|---|---|---|---|---|---|---|---|---|")
    saved, kept = matcher.TRANSPOSITIONS, []
    try:
        for label, th, transpositions in variants:
            matcher.TRANSPOSITIONS = transpositions
            matches, times = run_matches(examples, index, **th)
            off, control, _ = scores(examples, matches, False)
            on, _, _ = scores(examples, matches, True)
            times.sort()
            useful = on.useful_questions / on.questions if on.questions else 0.0
            print(f"| {label} | {off.rate(off.correct):.1%} | {off.rate(off.false_corrections):.1%} "
                  f"| {off.rate(off.rejected):.1%} | {on.rate(on.questions):.1%} | {useful:.0%} "
                  f"| {_duration(sum(times) / len(times))} | {_duration(times[int(0.95 * (len(times) - 1))])} "
                  f"| {control.rate(control.false_corrections):.1%} |")
            kept = matches
    finally:
        matcher.TRANSPOSITIONS = saved
    start = time.perf_counter()
    matcher.build_index(places.load(index.level), index.level, index.refused, places.load_landmarks(index.level),
                        places.load_finer(index.level))
    build_ms = (time.perf_counter() - start) * 1000
    print(f"\n\\* désambiguïsation activée. Index de {len(index.forms)} noms, construit une fois, "
          f"en {build_ms:.0f} ms (lecture du fichier comprise).")
    return kept


def _duration(us: float) -> str:
    return f"{us:.0f} µs" if us < 1000 else f"{us / 1000:.1f} ms"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.normalization.evaluate")
    parser.add_argument("--level", choices=places.LEVELS,
                        default=places.level_from_env(os.environ.get("TOR_PLACE_LEVEL")),
                        help="niveau le plus fin reconnu (défaut : TOR_PLACE_LEVEL, sinon commune)")
    parser.add_argument("--accept-departments", action="store_true",
                        default=normalization.flag_from_env(os.environ.get("TOR_ACCEPT_DEPARTMENTS")),
                        help="accepter les départements (défaut : TOR_ACCEPT_DEPARTMENTS, sinon refusés)")
    parser.add_argument("--calibrate", action="store_true", help="choisir les seuils sur la partie calibrage")
    parser.add_argument("--dump", metavar="FICHIER", help="écrire le jeu généré en CSV")
    parser.add_argument("--errors", action="store_true", help="lister les erreurs de la partie test")
    args = parser.parse_args(argv)

    index = matcher.default_index(args.level, args.accept_departments)
    examples = generate(args.level, args.accept_departments)
    calib, test = split(examples)
    departments = "acceptés" if args.accept_departments else "refusés"
    print(f"Niveau {args.level}, départements {departments} · jeu : {len(examples)} exemples · calibrage {len(calib)} · test {len(test)} "
          f"(graine {SEED}, séparation par lieu)")

    if args.dump:
        test_raws = {e.raw for e in test}
        with open(args.dump, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["raw", "expected", "category", "split"])
            for e in examples:
                writer.writerow([e.raw, e.expected or "", e.category, "test" if e.raw in test_raws else "calib"])
        print(f"Jeu écrit dans {args.dump}")

    preset = matcher.THRESHOLDS[args.level]
    current = {"high": preset.high, "low": preset.low, "margin": preset.margin}
    if args.calibrate:
        found = calibrate(calib, index)
        current = {k: found[k] for k in ("high", "low", "margin")}
        print(f"\nSeuils retenus sur le calibrage : {current} "
              f"(fausses corrections ≤ {MAX_FALSE_CORRECTIONS:.0%}, contrôle hors Bénin exclu)")
        print(f'À reporter dans matcher.THRESHOLDS : "{args.level}": Thresholds(high={found["high"]}, '
              f'low={found["low"]}, margin={found["margin"]}),')
        report("Calibrage", calib, run_matches(calib, index, **current)[0])

    print(f"\nSeuils évalués : {current}")
    matches = summary(test, index, current)
    report("Test · variante retenue", test, matches)

    if args.errors:
        print("\nErreurs (test, désambiguïsation désactivée) :")
        for e, m in zip(test, matches):
            if outcome(m, e.expected, False).correct == 0:
                print(f"  {e.category:11} {e.raw!r:24} attendu {e.expected!s:30} -> {m.name!s:30} "
                      f"{m.method} {m.score} {m.ambiguity or ''} {m.candidates}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
