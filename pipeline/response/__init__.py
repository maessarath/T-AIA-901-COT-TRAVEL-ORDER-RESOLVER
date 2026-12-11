"""Rédaction de la réponse (Haryis), entre l'étape 10 et l'étape 11.

Lit : ``route`` ou ``error``.
Écrit : ``answer`` = {"text_en"}.
Erreurs : aucune. Un texte est toujours produit, même si l'objet de requête est incomplet.

Phrase de trajet : la distance suit la règle du registre des décisions (format_distance).
Phrases d'erreur : modèles de pipeline/messages.py.

Le masquage des noms de lieux pour la traduction (<LOC_n>) est prêt dans mask_places et unmask_places.
Il n'est pas encore écrit dans l'objet de requête : les noms des champs restent à valider avec David (étape 11).
"""
from __future__ import annotations

import math
import re

from pipeline import messages
from pipeline.contract import ErrorCode

ROUTE_EN = "Your route: {path} ({distance})."

# Pas d'arrondi selon l'ordre de grandeur de la valeur brute : (borne haute exclue en mètres, pas en mètres).
ROUNDING_STEPS_M = [(100, 10), (1_000, 50), (10_000, 500)]
ROUNDING_STEP_ABOVE_M = 1_000
VERY_CLOSE_BELOW_M = 20


def run(req: dict) -> dict:
    error = req.get("error")
    route = req.get("route") or {}
    if error:
        text = _error_text(error)
    elif route.get("path") and route.get("distance_km") is not None:
        text = route_sentence(route["path"], route["distance_km"])
    else:
        text = messages.error_message(ErrorCode.INTERNAL_ERROR)
    req["answer"] = {"text_en": text}
    return req


def route_sentence(path: list[str], distance_km: float) -> str:
    return ROUTE_EN.format(path=", ".join(path), distance=format_distance(distance_km))


# ---------------------------------------------------------------------- distances
def round_distance_m(metres: float) -> int:
    """Étape 1 : arrondi au pas de la tranche de la valeur brute, la moitié vers le haut.

    Moins de 100 m : pas de 10 m ; moins de 1 km : 50 m ; moins de 10 km : 500 m ; au-delà : 1 km.
    """
    metres = round(metres, 6)  # efface le bruit des flottants (0.975 * 1000 = 974.999…)
    step = next((s for limit, s in ROUNDING_STEPS_M if metres < limit), ROUNDING_STEP_ABOVE_M)
    return int(math.floor(metres / step + 0.5) * step)


def format_distance(distance_km: float) -> str:
    """Étape 2 : l'expression est choisie sur la valeur déjà arrondie.

    980 m -> 1000 m -> « about 1 km » ; 18 m -> 20 m -> « about 20 metres » ; 14 m -> 10 m -> « very close ».
    """
    metres = round_distance_m(distance_km * 1000)
    if metres < VERY_CLOSE_BELOW_M:
        return "very close"
    if metres < 1_000:
        return f"about {metres} metres"
    km = metres / 1000
    return f"about {int(km) if km.is_integer() else km} km"


# ---------------------------------------------------------------------- marqueurs <LOC_n>
_MARKER = re.compile(r"<\s*LOC_(\d+)\s*>", re.IGNORECASE)


def mask_places(text: str, places: list[str]) -> tuple[str, dict[str, str]]:
    """Remplace chaque nom de lieu par <LOC_1>, <LOC_2>… dans l'ordre d'apparition.

    Les noms les plus longs passent en premier : « Abomey-Calavi » n'est pas coupé en « <LOC_1>-Calavi ».
    Un même lieu cité deux fois garde le même marqueur.
    """
    names = sorted({p for p in places if p}, key=len, reverse=True)
    if not names:
        return text, {}
    pattern = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, names)) + r")(?![\w-])")
    markers: dict[str, str] = {}

    def replace(found: re.Match) -> str:
        name = found.group(1)
        if name not in markers:
            markers[name] = f"<LOC_{len(markers) + 1}>"
        return markers[name]

    masked = pattern.sub(replace, text)
    return masked, {marker: name for name, marker in markers.items()}


def unmask_places(text: str, loc_map: dict[str, str]) -> str:
    """Réinsère les noms après la traduction. Tolère « < LOC_1 > » ou « <loc_1> » renvoyés par le traducteur."""
    return _MARKER.sub(lambda found: loc_map.get(f"<LOC_{found.group(1)}>", found.group(0)), text)


def _error_text(error: dict) -> str:
    try:
        code = ErrorCode(error.get("code")).value
    except ValueError:
        code = ErrorCode.INTERNAL_ERROR.value
    return messages.error_message(code, error.get("details"))
