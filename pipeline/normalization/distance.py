"""Distance d'édition entre deux chaînes, pour corriger les fautes de frappe (étape 7).

Distance utilisée : Damerau-Levenshtein restreinte (« optimal string alignment », OSA). C'est le nombre
minimal d'opérations pour passer d'une chaîne à l'autre, parmi :
    - insérer un caractère        (« Parkou »  -> « Parakou »)
    - supprimer un caractère      (« Parrakou » -> « Parakou »)
    - remplacer un caractère      (« Barakou » -> « Parakou »)
    - échanger deux voisins       (« Parakuo » -> « Parakou »), compté 1 au lieu de 2 pour Levenshtein.

Programmation dynamique : d[i][j] est la distance entre les i premiers caractères de a et les j premiers de b.
    d[i][0] = i, d[0][j] = j
    d[i][j] = min(d[i-1][j] + 1,                         suppression de a[i-1]
                  d[i][j-1] + 1,                         insertion de b[j-1]
                  d[i-1][j-1] + (a[i-1] != b[j-1]),      remplacement (gratuit si les lettres sont égales)
                  d[i-2][j-2] + 1)                       échange, si a[i-1] == b[j-2] et a[i-2] == b[j-1]

Complexité : O(len(a) × len(b)) en temps. On ne garde que les trois dernières lignes du tableau,
donc O(len(b)) en mémoire.

Coupure (max_dist) : le minimum d'une ligne ne diminue jamais d'une ligne à la suivante. Dès qu'il dépasse
max_dist, la distance finale le dépassera aussi : on arrête le calcul.
"""
from __future__ import annotations


def edit_distance(a: str, b: str, max_dist: int | None = None, transpositions: bool = True) -> int:
    """Distance d'édition entre a et b.

    max_dist : si la distance dépasse cette valeur, le calcul s'arrête et renvoie max_dist + 1.
    transpositions : False donne la distance de Levenshtein classique (sans échange de voisins).
    """
    if a == b:
        return 0
    if max_dist is not None and abs(len(a) - len(b)) > max_dist:
        return max_dist + 1  # il faut au moins |len(a) - len(b)| insertions ou suppressions
    if not a or not b:
        return _cap(len(a) or len(b), max_dist)

    before: list[int] = []                 # ligne i-2 (pour l'échange de voisins)
    previous = list(range(len(b) + 1))     # ligne i-1
    for i in range(1, len(a) + 1):
        current = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            value = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost)
            if transpositions and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                value = min(value, before[j - 2] + 1)
            current[j] = value
        if max_dist is not None and min(current) > max_dist:
            return max_dist + 1
        before, previous = previous, current
    return _cap(previous[-1], max_dist)


def similarity(a: str, b: str, max_dist: int | None = None, transpositions: bool = True) -> float:
    """Similarité entre 0 et 1 : 1 - distance / longueur de la plus longue chaîne.

    Diviser par la longueur rend les scores comparables : une faute sur « Natitingou » (10 lettres) pèse
    moins qu'une faute sur « Savè » (4 lettres).
    """
    longest = max(len(a), len(b))
    if longest == 0:
        return 1.0
    return 1 - edit_distance(a, b, max_dist, transpositions) / longest


def _cap(distance: int, max_dist: int | None) -> int:
    return distance if max_dist is None or distance <= max_dist else max_dist + 1
