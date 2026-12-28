"""Phrases types de réponse, rédigées en anglais par l'orchestrateur puis traduites à l'étape 11.

Les messages liés à la langue (étapes 1 et 2) ne peuvent pas être traduits dynamiquement :
ils sont préparés à l'avance dans les trois langues traitées.
"""
from __future__ import annotations

from pipeline.contract import DETECTED_LANGS, ErrorCode

ROUTE_EN = "Your route: {path} (about {km} km)."

# Trajet interne à une commune : le graphe relie des communes, il n'a pas de distance à donner.
SAME_CITY_EN = "{places} are in the same city, {city}. I can only compute routes between cities."
SAME_PLACE_EN = "Your departure and destination are the same city, {city}. I can only compute routes between cities."

ERROR_EN: dict[str, str] = {
    ErrorCode.ASR_EMPTY: "I did not understand. Could you speak closer to the microphone?",
    ErrorCode.NOT_TRIP: "I did not understand a trip request. Tell me where you leave from and where you want to go.",
    ErrorCode.MISSING_PLACE: "I am missing your departure or destination city.",
    ErrorCode.UNKNOWN_PLACE: "I do not know the city \"{place}\" in Benin. Please check the name.",
    # Une phrase par lieu douteux : {choices} = « Abomey or Abomey-Calavi ».
    ErrorCode.AMBIGUOUS_PLACE: "I am not sure about \"{place}\". Did you mean {choices}?",
    ErrorCode.NO_PATH: "I could not find a route between these two cities.",
    ErrorCode.INTERNAL_ERROR: "An error occurred. Please try again.",
}

# Messages fixes, sans traduction dynamique. Le texte fongbe est à fournir par l'équipe.
FIXED: dict[str, dict[str, str]] = {
    ErrorCode.EMPTY_INPUT: {
        "fra": "Je n’ai rien entendu. Pouvez-vous répéter ?",
        "eng": "I did not hear anything. Could you repeat?",
        "fon": "« message en fongbe à fournir »",
    },
    ErrorCode.AUDIO_UNREADABLE: {
        "fra": "Ce fichier audio ne peut pas être lu.",
        "eng": "This audio file cannot be read.",
        "fon": "« message en fongbe à fournir »",
    },
    ErrorCode.UNSUPPORTED_LANG: {
        "fra": "Langue détectée : {lang}. Elle n’est pas encore prise en charge. "
               "Merci de reformuler en fongbe, en français ou en anglais.",
        "eng": "Detected language: {lang}. It is not supported yet. Please try in Fongbe, French or English.",
        "fon": "« message en fongbe à fournir »",
    },
    ErrorCode.LANG_UNCERTAIN: {
        "fra": "Je n’ai pas reconnu votre langue. Choisissez : fongbe, français ou anglais.",
        "eng": "I did not recognise your language. Choose: Fongbe, French or English.",
        "fon": "« message en fongbe à fournir »",
    },
    ErrorCode.INTERNAL_ERROR: {
        "fra": "Une erreur est survenue. Merci de réessayer.",
        "eng": "An error occurred. Please try again.",
        "fon": "« message en fongbe à fournir »",
    },
}


def route_message(path: list[str], km: float) -> str:
    return ROUTE_EN.format(path=", ".join(path), km=round(km))


def same_city_message(places: list[str], city: str) -> str:
    """``places`` : lieux cités par l'usager, libellés compris (« Étoile rouge (Cotonou) »)."""
    if len(places) < 2:
        return SAME_PLACE_EN.format(city=city)
    return SAME_CITY_EN.format(places=f"{', '.join(places[:-1])} and {places[-1]}", city=city)


def error_message(code: str, details: dict | None = None) -> str:
    template = ERROR_EN.get(ErrorCode(code), ERROR_EN[ErrorCode.INTERNAL_ERROR])
    if ErrorCode(code) is ErrorCode.AMBIGUOUS_PLACE:
        ambiguities = (details or {}).get("ambiguities") or [{"raw": "?", "candidates": []}]
        return " ".join(template.format(place=a["raw"], choices=_or_list(a["candidates"])) for a in ambiguities)
    return template.format_map({"place": "?", **(details or {})})


def _or_list(items: list[str]) -> str:
    """["A"] -> "A" ; ["A", "B", "C"] -> "A, B or C"."""
    if len(items) < 2:
        return items[0] if items else "?"
    return f"{', '.join(items[:-1])} or {items[-1]}"


def fixed_message(code: str, lang_code: str | None = None) -> str:
    """Message trilingue (fra, eng, fon), une ligne par langue."""
    texts = FIXED.get(ErrorCode(code), FIXED[ErrorCode.INTERNAL_ERROR])
    lang_name = DETECTED_LANGS.get(lang_code or "", lang_code or "?")
    return "\n".join(texts[l].format(lang=lang_name) for l in ("fra", "eng", "fon"))
