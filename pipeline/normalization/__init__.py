"""Étape 7 · Normalisation des noms (Haryis).

Lit : ``places``.
Écrit : ``normalized`` = {"departure", "destination", "via"} sous la forme officielle du référentiel,
plus ``meta`` (forme reconnue, méthode, score, niveau, identifiant et candidats de chaque lieu).
Erreurs : UNKNOWN_PLACE ; AMBIGUOUS_PLACE si la désambiguïsation est activée.

Référentiel : data/places_benin.csv (places.py). Réglages, lus une fois à l'import :
    TOR_PLACE_LEVEL          niveau le plus fin reconnu : departement, commune (défaut), arrondissement, quartier.
                             Les niveaux plus larges restent reconnus.
    TOR_ACCEPT_DEPARTMENTS   1 : un département est accepté comme lieu (« Zou » -> Zou). Par défaut, il est
                             reconnu mais refusé : UNKNOWN_PLACE.
    TOR_DISAMBIGUATION       1 : un doute donne AMBIGUOUS_PLACE (question) au lieu de UNKNOWN_PLACE.

Lieux-repères (data/landmarks_benin.csv), quartiers et arrondissements : « Étoile rouge » ou « Kouhounou » donnent
``Cotonou`` dans le champ du contrat, seul nom connu du graphe ; le lieu cité est gardé dans ``meta.<champ>.precise_place``
(identifiant, nom, libellé à afficher, niveau).

Chaîne de correspondance : exacte, repère, partielle, quartier, puis approchée (voir matcher.py et README.md).
Un lieu douteux n'est jamais deviné :
    - désambiguïsation désactivée (par défaut, cadrage v1.0) : UNKNOWN_PLACE, candidats gardés dans ``meta`` ;
    - désambiguïsation activée (TOR_DISAMBIGUATION=1) : AMBIGUOUS_PLACE avec les candidats, puis resolve()
      applique le choix de l'utilisateur.
"""
from __future__ import annotations

import copy
import os

from pipeline.contract import ErrorCode, Status, Step, fail
from pipeline.normalization import matcher, places
from pipeline.normalization.matcher import Match


def flag_from_env(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


# Lus une seule fois, à l'import. Par défaut : les communes seules (niveau commune, départements refusés),
# sans désambiguïsation.
DISAMBIGUATION_ENABLED: bool = flag_from_env(os.environ.get("TOR_DISAMBIGUATION"))
PLACE_LEVEL: str = places.level_from_env(os.environ.get("TOR_PLACE_LEVEL"))
ACCEPT_DEPARTMENTS: bool = flag_from_env(os.environ.get("TOR_ACCEPT_DEPARTMENTS"))


def run(req: dict) -> dict:
    places = req.get("places") or {}
    via_raw = places.get("via") or []
    fields = {"departure": places.get("departure"), "destination": places.get("destination"),
              **{f"via[{i}]": raw for i, raw in enumerate(via_raw)}}
    index = matcher.default_index(PLACE_LEVEL, ACCEPT_DEPARTMENTS)
    matches = {name: matcher.match(raw, index) for name, raw in fields.items()}

    via = [matches[f"via[{i}]"] for i in range(len(via_raw))]
    req["normalized"] = {
        "departure": matches["departure"].name,
        "destination": matches["destination"].name,
        "via": [m.name for m in via],
        "meta": {"departure": matches["departure"].meta(), "destination": matches["destination"].meta(),
                 "via": [m.meta() for m in via]},
    }

    # Un lieu inconnu passe avant un lieu douteux : inutile de poser une question si la demande échoue.
    unknown = [m for m in matches.values() if not m.resolved and not m.ambiguous]
    if unknown:
        first = unknown[0]
        if first.refused:
            return _unknown(req, first, f"Place '{first.raw}' is a {first.level} ({first.form}), "
                                        f"not accepted as a place (level: {PLACE_LEVEL}).")
        return _unknown(req, first, f"Place '{first.raw}' not found in Benin referential (level: {PLACE_LEVEL}).")
    doubtful = {name: m for name, m in matches.items() if m.ambiguous}
    if not doubtful:
        return req
    first = next(iter(doubtful.values()))
    if not DISAMBIGUATION_ENABLED:
        return _unknown(req, first, f"Place '{first.raw}' not resolved without doubt "
                                    f"({first.ambiguity}: {', '.join(first.candidates)}).")
    return fail(req, ErrorCode.AMBIGUOUS_PLACE, Step.NORMALIZATION,
                f"Place '{first.raw}' is ambiguous ({first.ambiguity}): {', '.join(first.candidates)}.",
                place=first.raw,
                ambiguities=[{"field": name, "raw": m.raw, "candidates": m.candidates}
                             for name, m in doubtful.items()])


def resolve(req: dict, choices: dict[str, str] | None) -> dict:
    """Applique le choix de l'utilisateur après AMBIGUOUS_PLACE, par ex. {"destination": "Abomey-Calavi"}.

    Chaque lieu douteux doit recevoir un choix pris parmi ses candidats. Sinon, l'erreur reste en place.
    """
    error = req.get("error") or {}
    if error.get("code") != ErrorCode.AMBIGUOUS_PLACE.value or not choices:
        return req
    ambiguities = (error.get("details") or {}).get("ambiguities") or []
    index = matcher.default_index(PLACE_LEVEL, ACCEPT_DEPARTMENTS)
    norm = copy.deepcopy(req.get("normalized") or {})  # tout ou rien : on modifie une copie
    try:
        if not ambiguities or any(choices.get(a["field"]) not in a["candidates"] for a in ambiguities):
            return req
        for a in ambiguities:
            choice = choices[a["field"]]
            precise = matcher.chosen(a.get("raw"), choice, index)
            name = precise.parent.label if precise else choice
            if a["field"].startswith("via["):
                i = int(a["field"][4:-1])
                norm["via"][i], meta = name, norm["meta"]["via"][i]
            else:
                norm[a["field"]], meta = name, norm["meta"][a["field"]]
            meta.update(method="user", form=choice)
            if precise:
                meta.update(level=precise.parent.level, id=precise.parent.id, precise_place=matcher.precise_place_meta(precise))
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return req  # objet de requête malformé : on garde l'erreur
    req["normalized"] = norm
    req["status"], req["error"] = Status.RUNNING.value, None
    return req


def _unknown(req: dict, m: Match, message: str) -> dict:
    return fail(req, ErrorCode.UNKNOWN_PLACE, Step.NORMALIZATION, message, place=m.raw)
