"""Index du référentiel et chaîne de correspondance de l'étape 7.

Chaîne, de la moins coûteuse à la plus coûteuse, sur la clé referential.key() (minuscules, sans accents,
tirets et apostrophes remplacés par des espaces) :

1. exacte     : la clé est celle d'un nom du référentiel.
2. repère     : la clé est celle d'un lieu-repère (« Étoile rouge » -> Cotonou), mot générique compris ou non
                (« place de l'Étoile rouge »).
3. partielle  : tous les mots du terme figurent dans un nom (« Porto » -> Porto-Novo).
4. quartier   : au niveau commune, le nom est celui d'un arrondissement ou d'un quartier d'une seule commune
                (« Kouhounou » -> Cotonou), ou un mot commun à plusieurs quartiers de cette seule commune. Un nom qui
                existe est respecté, même proche d'une autre commune (« Kéou », quartier de Za-Kpota).
5. approchée  : similarité d'édition (distance.py) au-dessus du seuil haut, avec une marge nette sur le 2e. Un
                repère ne l'emporte que s'il ressemble plus au terme que tout lieu, à partir de LANDMARK_MIN. Au
                niveau commune, un quartier mal écrit n'est pas corrigé.
6. sinon      : pas de correspondance.

Repères et quartiers passent avant l'approchée, qui ne connaît que les lieux de l'index : sinon « Cadjèhoun »
(Cotonou) serait corrigé en Adjohoun (0,78), « Kouhounou » (Cotonou) en Gogounou (0,67).

Niveaux : l'index contient les lieux du niveau choisi et des niveaux plus larges (places.py). Un même nom
présent à plusieurs niveaux désigne le lieu le plus large : « Lokossa » est la commune, pas l'un des
7 quartiers de ce nom. Au même niveau, plusieurs lieux de même nom sont des homonymes (D1).

Niveaux refusés : les départements sont reconnus mais refusés par défaut (TOR_ACCEPT_DEPARTMENTS). Ils restent
dans l'index pour que « Couffo » soit reconnu comme département refusé, et non corrigé en Toffo (0,67).

Jamais de devinette silencieuse : si plusieurs lieux restent possibles, ou si le seul candidat est
incertain, le résultat est marqué ambigu (cas D1 à D4) et aucun nom n'est retenu.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

from pipeline import referential
from pipeline.normalization import places
from pipeline.normalization.distance import edit_distance
from pipeline.normalization.places import PrecisePlace


@dataclass(frozen=True)
class Thresholds:
    """Seuils de similarité (similarité = 1 - distance / longueur de la plus longue chaîne)."""
    high: float    # au-dessus : correction automatique possible
    low: float     # en dessous : le candidat est écarté
    margin: float  # écart minimal entre le 1er et le 2e candidat pour corriger sans demander


# Un jeu de seuils par niveau : plus la liste de noms est longue, plus une faute tombe par hasard sur un
# autre lieu. Choisis sur la partie calibrage du jeu d'évaluation :
#     python -m pipeline.normalization.evaluate --level <niveau> --calibrate
# Critère : au plus 1 % de fausses corrections, puis exactitude maximale (détail dans README.md).
THRESHOLDS = {
    "departement": Thresholds(high=0.60, low=0.60, margin=0.20),
    "commune": Thresholds(high=0.65, low=0.60, margin=0.00),
    "arrondissement": Thresholds(high=0.70, low=0.65, margin=0.15),
    "quartier": Thresholds(high=0.80, low=0.50, margin=0.10),
}
# Repère mal écrit : accepté à partir de ce seuil, s'il ressemble plus au terme que toute commune. Les noms exacts de
# quartier sont cherchés avant : aucun n'est pris pour un repère (mesure dans README.md).
LANDMARK_MIN = 0.80
# Un mot commun à plusieurs quartiers ne désigne un lieu qu'à partir de 4 lettres (« la », « ste » : non).
SHARED_WORD_MIN_LETTERS = 4
MAX_CANDIDATES = 3
TRANSPOSITIONS = True  # échange de deux voisines compté comme 1 faute (Damerau) ; False : Levenshtein

# Cas de doute (désambiguïsation).
HOMONYM = "homonym"          # D1 : la clé exacte désigne plusieurs villes
PARTIAL = "partial"          # D2 : le terme est inclus dans plusieurs noms
CLOSE_TYPOS = "close_typos"  # D3 : plusieurs candidats proches, écart trop faible
UNCERTAIN = "uncertain"      # D4 : candidat(s) entre le seuil bas et le seuil haut


@dataclass(frozen=True)
class Form:
    """Une façon d'écrire un lieu : son nom, ou une variante si un cas l'a rendue nécessaire."""
    key: str
    text: str
    name: str     # libellé renvoyé (Place.label), unique par lieu
    place_id: str
    level: str
    rank: int     # 0 = département … 3 = quartier
    is_alias: bool
    words: frozenset[str]


# Mot générique autour d'un repère, en français et en anglais (l'étape 6 lit aussi la traduction). Il est retiré
# pour chercher un repère seulement : « marché Dantokpa », « Dantokpa market » -> Dantokpa. Sur la clé de comparaison.
_GENERIC_BEFORE = re.compile(r"^(?:(?:le|la|les|l|the) )?(?:carrefour|rond point|place|marche|quartier|gare)"
                             r" (?:(?:de la|de l|du|des|de|d) )?")
_GENERIC_AFTER = re.compile(r" (?:market|square|roundabout|crossroads|junction|neighbou?rhood)$")


@dataclass(frozen=True)
class Index:
    level: str                           # niveau le plus fin reconnu
    by_key: dict[str, tuple[Form, ...]]  # clé -> formes du niveau le plus large qui porte ce nom
    forms: tuple[Form, ...]
    refused: frozenset[str] = frozenset()  # niveaux reconnus mais refusés (UNKNOWN_PLACE)
    landmarks: dict[str, tuple[PrecisePlace, ...]] = field(default_factory=dict)  # clé -> repères de ce nom
    finer: dict[str, tuple[PrecisePlace, ...]] = field(default_factory=dict)  # clé -> quartiers, arrondissements de ce nom
    finer_words: dict[str, frozenset[str]] = field(default_factory=dict)  # mot -> clés de finer qui le contiennent


@dataclass
class Match:
    """Résultat pour un nom de lieu. name vaut None si le lieu n'est pas résolu."""
    raw: str | None
    name: str | None = None
    method: str = "none"   # exact | alias | landmark | partial | quartier | fuzzy | none (user : choix de l'usager)
    form: str | None = None
    score: float = 0.0
    candidates: list[str] = field(default_factory=list)
    ambiguity: str | None = None
    level: str | None = None
    place_id: str | None = None
    refused: bool = False  # lieu reconnu, mais d'un niveau refusé (département par défaut)
    precise_place: PrecisePlace | None = None  # repère ou quartier cité ; name est alors le lieu qui le contient

    @property
    def resolved(self) -> bool:
        return self.name is not None

    @property
    def ambiguous(self) -> bool:
        return self.ambiguity is not None

    def meta(self) -> dict:
        out = {"raw": self.raw, "method": self.method, "score": self.score}
        if self.form is not None:
            out["form"] = self.form
        if self.level is not None:
            out["level"], out["id"] = self.level, self.place_id
        if self.precise_place is not None:
            out["precise_place"] = precise_place_meta(self.precise_place)
        if self.refused:
            out["refused"] = True
        if self.ambiguity:
            out["ambiguity"] = self.ambiguity
            out["candidates"] = self.candidates
        return out


def precise_place_meta(place: PrecisePlace) -> dict:
    return {"id": place.id, "name": place.name, "label": place.label, "level": place.level}


# ---------------------------------------------------------------------- index
def build_index(entries: list[places.Place], level: str = places.DEFAULT_LEVEL,
                refused: frozenset[str] = frozenset(), landmarks: list[PrecisePlace] | None = None,
                finer: list[PrecisePlace] | None = None) -> Index:
    """Construit l'index à partir des lieux reconnus (places.load(level)).

    Un nom porté à plusieurs niveaux ne garde que le niveau le plus large : la forme d'un niveau plus fin
    est retirée de l'index, pour les trois étapes de la chaîne.
    """
    candidates: list[Form] = []
    for p in entries:
        seen: set[str] = set()
        for text, is_alias in [(p.name, False), *((a, True) for a in p.aliases)]:
            k = referential.key(text)
            if k and k not in seen:  # une variante de même clé que le nom n'apporte rien
                seen.add(k)
                candidates.append(Form(k, text, p.label, p.id, p.level, p.rank, is_alias, frozenset(k.split())))
    coarsest: dict[str, int] = {}
    for form in candidates:
        coarsest[form.key] = min(form.rank, coarsest.get(form.key, form.rank))
    forms = tuple(f for f in candidates if f.rank == coarsest[f.key])
    by_key: dict[str, list[Form]] = defaultdict(list)
    for form in forms:
        by_key[form.key].append(form)
    named: dict[str, list[PrecisePlace]] = defaultdict(list)
    for landmark in landmarks or []:
        texts = [referential.key(t) for t in (landmark.name, *landmark.aliases)]
        for k in _unique([*texts, *map(_without_generic, texts)]):
            named[k].append(landmark)
    return Index(level, {k: tuple(v) for k, v in by_key.items()}, forms, frozenset(refused),
                 {k: tuple(v) for k, v in named.items()}, *_finer_index(finer or []))


def _finer_index(finer: list[PrecisePlace]) -> tuple[dict[str, tuple[PrecisePlace, ...]], dict[str, frozenset[str]]]:
    by_key: dict[str, list[PrecisePlace]] = defaultdict(list)
    words: dict[str, set[str]] = defaultdict(set)
    for place in finer:
        k = referential.key(place.name)
        by_key[k].append(place)
        for word in k.split():
            words[word].add(k)
    return {k: tuple(v) for k, v in by_key.items()}, {w: frozenset(ks) for w, ks in words.items()}


@lru_cache(maxsize=None)
def default_index(level: str = places.DEFAULT_LEVEL, accept_departments: bool = False) -> Index:
    """Index du référentiel pour un niveau, construit au premier appel puis gardé en mémoire."""
    refused = frozenset() if accept_departments else frozenset({"departement"})
    return build_index(places.load(level), level, refused, places.load_landmarks(level),
                       places.load_finer(level))


# ---------------------------------------------------------------------- chaîne
def match(raw: str | None, index: Index | None = None, high: float | None = None, low: float | None = None,
          margin: float | None = None, landmark_min: float | None = None) -> Match:
    """Ramène un nom de lieu à son nom officiel, en suivant la chaîne exacte -> partielle -> approchée.

    Les seuils non précisés sont ceux du niveau de l'index (THRESHOLDS), lus au moment de l'appel.
    """
    index = index or default_index()
    preset = THRESHOLDS[index.level]
    high = preset.high if high is None else high
    low = preset.low if low is None else low
    margin = preset.margin if margin is None else margin
    term = referential.key(raw or "")
    if not term:
        return Match(raw)
    found = exact_or_partial(raw, term, index)
    if found is not None:
        return found
    # Pour juger la marge, il faut connaître le 2e candidat jusqu'à high - margin, même sous le seuil bas.
    scored = fuzzy_scores(term, index, min(low, high - margin))
    found = decide(raw, scored, high, low, margin, index.refused)
    landmark_min = LANDMARK_MIN if landmark_min is None else landmark_min
    return prefer_landmark(raw, found, scored, landmark_scores(term, index, landmark_min))


def exact_or_partial(raw: str | None, term: str, index: Index) -> Match | None:
    """Étapes 1 à 4 (tout sauf la similarité). Renvoie None si aucune ne trouve de candidat."""
    forms = index.by_key.get(term)
    if forms:
        names = _unique(f.name for f in forms)
        if len(names) == 1:
            return _resolved(raw, forms[0], "alias" if forms[0].is_alias else "exact", 1.0, index.refused)
        return _doubt(raw, "exact", 1.0, list(forms), HOMONYM, index.refused)

    named = index.landmarks.get(term) or index.landmarks.get(_without_generic(term))
    if named:
        return _precise(raw, "landmark", 1.0, list(named), HOMONYM)

    words = frozenset(term.split())
    covering = [f for f in index.forms if words <= f.words]
    if not covering:
        return finer_match(raw, term, index) or finer_match(raw, _without_generic(term), index)
    top = min(f.rank for f in covering)  # le niveau le plus large l'emporte, comme pour l'exacte
    covering = [f for f in covering if f.rank == top]
    # Part des mots du nom couverts par le terme : « Porto » couvre la moitié de « Porto Novo ».
    best: dict[str, tuple[float, Form]] = {}
    for form in covering:
        coverage = round(len(words) / len(form.words), 4)
        if coverage > best.get(form.name, (-1.0, form))[0]:
            best[form.name] = (coverage, form)
    ranked = sorted(best.items(), key=lambda item: (-item[1][0], item[0]))
    if len(ranked) == 1:
        _, (coverage, form) = ranked[0]
        return _resolved(raw, form, "partial", coverage, index.refused)
    return _doubt(raw, "partial", ranked[0][1][0], [form for _, (_, form) in ranked], PARTIAL, index.refused)


def finer_match(raw: str | None, term: str, index: Index) -> Match | None:
    """Étape 4 : la commune, d'après un nom d'arrondissement ou de quartier. None si rien ne correspond."""
    choices, exact = finer_choices(term, index)
    if not choices:
        return None
    if len(choices) > 1 and not exact:
        return Match(raw)  # mot courant dans plusieurs communes (« gare ») : refusé, sans question ni similarité
    score = 1.0 if exact else round(len(term.split()) / min(map(len, map(str.split, _finer_keys(term, index)))), 4)
    return _precise(raw, "quartier", score, choices, HOMONYM)


def finer_choices(term: str, index: Index) -> tuple[list[PrecisePlace], bool]:
    """(un lieu par commune possible, le terme est-il un nom complet).

    Tous les noms qui contiennent le terme comptent : « Gbégamey » est un quartier d'Allada et de Bantè, mais aussi le
    début de 5 quartiers de Cotonou, soit trois communes. Un mot présent dans un seul nom ne suffit pas (« marché » ne
    désigne pas MACHAYAN-MARCHE).
    """
    exact = index.finer.get(term, ())
    found = [*exact, *(place for k in _finer_keys(term, index) if k != term for place in index.finer[k])]
    if not exact and (len(found) < 2 or len(term.replace(" ", "")) < SHARED_WORD_MIN_LETTERS):
        return [], False
    choices = []
    for commune in {place.parent.id: place.parent for place in found}.values():
        named = [place for place in exact if place.parent.id == commune.id]
        # Plusieurs quartiers possibles dans la commune : la commune est sûre, le quartier ne l'est pas.
        name = named[0].name if named else places.display_name(term)
        choices.append(named[0] if len(named) == 1 else PrecisePlace(None, name, commune, (), "quartier"))
    return choices, bool(exact)


def _finer_keys(term: str, index: Index) -> list[str]:
    """Noms de quartier et d'arrondissement qui contiennent tous les mots du terme."""
    words = term.split()
    return sorted(frozenset.intersection(*(index.finer_words.get(w, frozenset()) for w in words))) if words else []


def chosen(raw: str | None, label: str, index: Index) -> PrecisePlace | None:
    """Repère ou quartier choisi par l'usager après une question ; None si le choix est un lieu de l'index."""
    term = referential.key(raw or "")
    landmarks = [x for group in index.landmarks.values() for x in group]
    finer = [*finer_choices(term, index)[0], *finer_choices(_without_generic(term), index)[0]]
    return next((x for x in (*landmarks, *finer) if x.label == label), None)


def fuzzy_scores(term: str, index: Index, low: float) -> list[tuple[float, str, Form]]:
    """Étape 5 : (similarité, libellé, forme) pour chaque lieu au-dessus de low, du meilleur au moins bon.

    Filtre bon marché avant la distance : une distance vaut au moins l'écart de longueur. Si cet écart
    suffit déjà à passer sous le seuil bas, la forme est écartée sans calcul. Ce filtre n'écarte jamais
    un bon candidat (contrairement à un filtre sur la première lettre : « Barakou » pour Parakou).
    """
    best: dict[str, tuple[float, Form]] = {}
    for form in index.forms:
        longest = max(len(term), len(form.key))
        allowed = int((1 - low) * longest + 1e-9)  # distance maximale pour rester au-dessus de low
        if abs(len(term) - len(form.key)) > allowed:
            continue
        distance = edit_distance(term, form.key, allowed, TRANSPOSITIONS)
        if distance > allowed:
            continue
        score = round(1 - distance / longest, 4)
        if score > best.get(form.name, (-1.0, None))[0]:
            best[form.name] = (score, form)
    return sorted(((s, name, form) for name, (s, form) in best.items()), key=lambda x: (-x[0], x[1]))


def decide(raw: str | None, scored: list[tuple[float, str, Form]], high: float, low: float,
           margin: float, refused: frozenset[str] = frozenset()) -> Match:
    """Décision de l'étape 5 à partir des scores : corriger, signaler un doute, ou rejeter.

    La correction ne dépend que de high et margin : l'écart se mesure avec le 2e candidat, même s'il est
    sous le seuil bas (scored doit donc descendre jusqu'à high - margin). Le seuil bas ne règle que les
    candidats proposés quand on doute.
    """
    kept = [s for s in scored if s[0] >= low]
    if not kept:
        return Match(raw, score=scored[0][0] if scored else 0.0)
    best_score, _, best_form = kept[0]
    gap = round(best_score - (scored[1][0] if len(scored) > 1 else 0.0), 4)
    if best_score >= high and gap >= margin and gap > 0:
        return _resolved(raw, best_form, "fuzzy", best_score, refused)
    return _doubt(raw, "fuzzy", best_score, [form for _, _, form in kept],
                  CLOSE_TYPOS if best_score >= high else UNCERTAIN, refused)


def landmark_scores(term: str, index: Index, low: float) -> list[tuple[float, PrecisePlace]]:
    """Étape 5 pour les repères : (similarité, repère) au-dessus de low, du meilleur au moins bon.

    Même filtre sur l'écart de longueur que fuzzy_scores."""
    term = _without_generic(term)
    best: dict[str, tuple[float, PrecisePlace]] = {}
    for k, group in index.landmarks.items():
        longest = max(len(term), len(k))
        allowed = int((1 - low) * longest + 1e-9)
        if abs(len(term) - len(k)) > allowed:
            continue
        distance = edit_distance(term, k, allowed, TRANSPOSITIONS)
        if distance > allowed:
            continue
        score = round(1 - distance / longest, 4)
        for landmark in group:
            if score > best.get(landmark.id, (-1.0, landmark))[0]:
                best[landmark.id] = (score, landmark)
    return sorted(best.values(), key=lambda x: (-x[0], x[1].id))


def prefer_landmark(raw: str | None, found: Match, scored: list[tuple[float, str, Form]],
                    landmarks: list[tuple[float, PrecisePlace]]) -> Match:
    """Repère le plus proche (landmarks : ceux au-dessus de LANDMARK_MIN) s'il ressemble plus au terme que tout lieu du
    référentiel ; à égalité, on doute."""
    best_place = scored[0][0] if scored else 0.0
    if not landmarks or landmarks[0][0] < best_place:
        return found
    score = landmarks[0][0]
    nearest = [x for s, x in landmarks if s == score]
    if score > best_place:
        return _precise(raw, "fuzzy", score, nearest, CLOSE_TYPOS)
    tied = found.candidates or [found.name] * found.resolved
    return Match(raw, method="fuzzy", score=score, ambiguity=CLOSE_TYPOS,
                 candidates=_unique([*tied, *(x.label for x in nearest)])[:MAX_CANDIDATES])


def _precise(raw: str | None, method: str, score: float, group: list[PrecisePlace], ambiguity: str) -> Match:
    if len(group) > 1:
        return Match(raw, method=method, score=score, candidates=[x.label for x in group][:MAX_CANDIDATES],
                     ambiguity=ambiguity)
    landmark = group[0]
    return Match(raw, landmark.parent.label, method, landmark.name, score, level=landmark.parent.level,
                 place_id=landmark.parent.id, precise_place=landmark)


def _without_generic(term: str) -> str:
    return _GENERIC_AFTER.sub("", _GENERIC_BEFORE.sub("", term)) or term


def _resolved(raw: str | None, form: Form, method: str, score: float, refused: frozenset[str]) -> Match:
    if form.level in refused:  # reconnu, mais refusé : aucun nom renvoyé
        return Match(raw, None, method, form.text, score, level=form.level, place_id=form.place_id, refused=True)
    return Match(raw, form.name, method, form.text, score, level=form.level, place_id=form.place_id)


def _doubt(raw: str | None, method: str, score: float, forms: list[Form], ambiguity: str,
           refused: frozenset[str]) -> Match:
    """Cas de doute. Les lieux d'un niveau refusé ne sont jamais proposés ; s'il n'en reste aucun, le lieu
    est rejeté comme inconnu."""
    names = _unique(f.name for f in forms if f.level not in refused)
    if not names:
        return Match(raw, method=method, score=score)
    return Match(raw, method=method, score=score, candidates=names[:MAX_CANDIDATES], ambiguity=ambiguity)


def _unique(items) -> list[str]:
    return list(dict.fromkeys(items))
