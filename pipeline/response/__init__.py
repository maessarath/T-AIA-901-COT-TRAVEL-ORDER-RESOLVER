"""Rédaction de la réponse (Haryis), entre l'étape 10 et l'étape 11.

Lit : ``route`` ou ``error`` ; ``created_at`` (heure de la demande, prise comme heure de départ).
Écrit : ``answer`` = {"text_en", "meta"} ; ``meta`` garde les valeurs canoniques (heures ISO, vitesse).
Erreurs : aucune. Un texte est toujours produit, même si l'objet de requête est incomplet.

Phrase de trajet : tous les nœuds du chemin, la distance totale estimée (règle d'arrondi, format_distance),
l'heure de départ (maintenant), l'heure et la date d'arrivée estimées avec une vitesse moyenne :
    Your route: Cotonou, Bohicon, Dassa-Zoumè, Parakou. The estimated total distance is about 415 km.
    If you leave now (10:00), you will arrive around 16:55 on 11/12/2026, at an average speed of 60 km/h.
Heures à l'heure du Bénin (UTC+1, sans heure d'été). Vitesse moyenne : TOR_AVERAGE_SPEED_KMH (60 par défaut).
Phrases d'erreur : modèles de pipeline/messages.py.

Le masquage des noms de lieux pour la traduction (<LOC_n>) est prêt dans mask_places et unmask_places.
Il n'est pas encore écrit dans l'objet de requête : les noms des champs restent à valider avec David (étape 11).
"""
from __future__ import annotations

import math
import os
import re
from datetime import datetime, timedelta, timezone

from pipeline import messages
from pipeline.contract import ErrorCode

ROUTE_EN = ("Your route: {path}. {distance} "
            "If you leave now ({departure}), you will arrive around {arrival} on {date}, "
            "at an average speed of {speed} km/h.")
DISTANCE_EN = "The estimated total distance is {distance}."
VERY_CLOSE_EN = "The destination is very close."

BENIN_TIME = timezone(timedelta(hours=1), "WAT")  # heure d'Afrique de l'Ouest, pas d'heure d'été au Bénin
DEFAULT_SPEED_KMH = 60.0  # hypothèse : routes nationales, traversées de villes comprises (à valider)


def speed_from_env(value: str | None) -> float:
    """Valeur de TOR_AVERAGE_SPEED_KMH. Une valeur invalide est une erreur de configuration : on s'arrête net."""
    if value is None or not value.strip():
        return DEFAULT_SPEED_KMH
    speed = float(value)
    if not math.isfinite(speed) or speed <= 0:
        raise ValueError(f"TOR_AVERAGE_SPEED_KMH={value!r} : une vitesse strictement positive est attendue")
    return speed


AVERAGE_SPEED_KMH: float = speed_from_env(os.environ.get("TOR_AVERAGE_SPEED_KMH"))

# Pas d'arrondi selon l'ordre de grandeur de la valeur brute : (borne haute exclue en mètres, pas en mètres).
ROUNDING_STEPS_M = [(100, 10), (1_000, 50), (10_000, 500)]
ROUNDING_STEP_ABOVE_M = 1_000
VERY_CLOSE_BELOW_M = 20


def run(req: dict) -> dict:
    error = req.get("error")
    route = req.get("route") or {}
    if error:
        req["answer"] = {"text_en": _error_text(error)}
    elif route.get("path") and route.get("distance_km") is not None:
        departure = departure_time(req.get("created_at"))
        arrival = arrival_time(departure, route["distance_km"], AVERAGE_SPEED_KMH)
        req["answer"] = {
            "text_en": route_sentence(route["path"], route["distance_km"], departure, arrival, AVERAGE_SPEED_KMH),
            "meta": {"departure_time": departure.isoformat(), "arrival_time": arrival.isoformat(),
                     "average_speed_kmh": AVERAGE_SPEED_KMH},
        }
    else:
        req["answer"] = {"text_en": messages.error_message(ErrorCode.INTERNAL_ERROR)}
    return req


def route_sentence(path: list[str], distance_km: float, departure: datetime, arrival: datetime,
                   speed_kmh: float) -> str:
    """Tous les nœuds du chemin, distance estimée, départ maintenant, arrivée estimée, vitesse moyenne."""
    distance = format_distance(distance_km)
    distance = VERY_CLOSE_EN if distance == "very close" else DISTANCE_EN.format(distance=distance)
    return ROUTE_EN.format(path=", ".join(path), distance=distance,
                           departure=departure.strftime("%H:%M"), arrival=arrival.strftime("%H:%M"),
                           date=arrival.strftime("%d/%m/%Y"), speed=_number(speed_kmh))


# ---------------------------------------------------------------------- heures
def departure_time(created_at: str | None) -> datetime:
    """Heure de départ : celle de la demande (``created_at``, UTC), à l'heure du Bénin, à la minute.

    Si elle manque ou est illisible : l'heure courante.
    """
    try:
        moment = datetime.fromisoformat(str(created_at).replace("Z", "+00:00"))
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
    except ValueError:
        moment = datetime.now(timezone.utc)
    return moment.astimezone(BENIN_TIME).replace(second=0, microsecond=0)


def arrival_time(departure: datetime, distance_km: float, speed_kmh: float) -> datetime:
    """Départ + distance / vitesse, à la minute la plus proche (la demi-minute vers le haut)."""
    minutes = math.floor(distance_km / speed_kmh * 60 + 0.5)
    return departure + timedelta(minutes=minutes)


def _number(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else str(value)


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
