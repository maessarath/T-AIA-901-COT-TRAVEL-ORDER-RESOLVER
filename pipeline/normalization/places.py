"""Référentiel des lieux du Bénin pour l'étape 7 : départements, communes, arrondissements, quartiers.

Fichier : data/places_benin.csv, produit par build_places.py à partir de deux sources :
    départements et communes      HDX COD-AB Bénin (UN SALB / FAO, 2023, CC BY-IGO) : noms officiels accentués
    arrondissements et quartiers  leplutonien/decoupage_territorial_benin (2017, GPL-3.0), non officiel

Le niveau choisi (TOR_PLACE_LEVEL) est le niveau le plus fin reconnu : les niveaux plus larges restent
reconnus. Au niveau « commune » (défaut), on reconnaît les départements et les communes.

Lieux-repères : data/landmarks_benin.csv, liste courte relue à la main (« Étoile rouge », « Dantokpa »…). Un repère
est rapporté au lieu du référentiel qui le contient (``parent_id``), remonté au niveau choisi.

Quartiers et arrondissements : au niveau commune, ils servent à retrouver la commune (« Kouhounou » -> Cotonou).
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from pipeline.contract import DATA_DIR
from pipeline.referential import key

PLACES_FILE = DATA_DIR / "places_benin.csv"
LANDMARKS_FILE = DATA_DIR / "landmarks_benin.csv"

LEVELS = ("departement", "commune", "arrondissement", "quartier")  # du plus large au plus fin
DEFAULT_LEVEL = "commune"


@dataclass(frozen=True)
class Place:
    id: str               # code hiérarchique : BEN.010 (département), BEN.010.003 (commune), puis .001…
    level: str
    name: str             # nom tel qu'il figure dans la source
    department: str
    commune: str          # vide pour un département
    arrondissement: str   # vide au-dessus du quartier
    aliases: tuple[str, ...] = ()

    @property
    def rank(self) -> int:
        return LEVELS.index(self.level)

    @property
    def label(self) -> str:
        """Nom renvoyé dans ``normalized``. Sous la commune, un nom seul n'est pas unique (« ZONGO » : 11 fois)."""
        if self.level == "arrondissement":
            return f"{self.name} ({self.commune})"
        if self.level == "quartier":
            return f"{self.name} ({self.arrondissement}, {self.commune})"
        return self.name


@dataclass(frozen=True)
class PrecisePlace:
    """Lieu cité par l'usager mais plus fin que le lieu renvoyé : lieu-repère, quartier ou arrondissement.

    L'identifiant d'un repère (BEN.900.nnn) ne dépend pas de son rattachement, qui peut être corrigé sans le changer.
    """
    id: str | None  # None : le nom couvre plusieurs quartiers d'une même commune (« Cadjehoun »)
    name: str
    parent: Place   # lieu qui le contient, au niveau choisi ou plus large
    aliases: tuple[str, ...] = ()
    level: str = "landmark"  # landmark | arrondissement | quartier

    @property
    def label(self) -> str:
        """Nom à afficher : « Étoile rouge (Cotonou) » ; au niveau quartier, « Marché X (QUARTIER, Commune) »."""
        if key(self.name) == key(self.parent.name):
            return self.parent.label
        if self.parent.level == "commune":
            return f"{self.name} ({self.parent.name})"
        return f"{self.name} ({self.parent.name}, {self.parent.commune})"


def level_from_env(value: str | None) -> str:
    """Valeur de TOR_PLACE_LEVEL. Une valeur inconnue est une erreur de configuration : on s'arrête net."""
    level = (value or DEFAULT_LEVEL).strip().lower()
    if level not in LEVELS:
        raise ValueError(f"TOR_PLACE_LEVEL={value!r} : valeurs possibles {', '.join(LEVELS)}")
    return level


def load(level: str = DEFAULT_LEVEL, path: Path = PLACES_FILE) -> list[Place]:
    """Lieux reconnus au niveau ``level`` : ce niveau et tous les niveaux plus larges."""
    finest = LEVELS.index(level)
    with path.open(encoding="utf-8") as f:
        places = [Place(row["id"], row["level"], row["name"], row["department"], row["commune"],
                        row["arrondissement"], tuple(a for a in (row.get("aliases") or "").split("|") if a))
                  for row in csv.DictReader(f)]
    return [p for p in places if p.rank <= finest]


def load_landmarks(level: str = DEFAULT_LEVEL, path: Path | None = None,
                   places_path: Path | None = None) -> list[PrecisePlace]:
    """Repères, rattachés au lieu le plus fin connu sans dépasser ``level``.

    Un repère n'est rattaché qu'à ce qui est sûr : au niveau quartier, « Étoile rouge » reste rapportée à Cotonou
    tant que son quartier n'est pas établi. Au niveau département, les communes ne sont pas reconnues : les repères
    non plus. Un ``parent_id`` absent du référentiel est une erreur de données : on s'arrête net.
    """
    if LEVELS.index(level) < LEVELS.index("commune"):
        return []
    by_id = {p.id: p for p in load(level, places_path or PLACES_FILE)}
    landmarks = []
    with (path or LANDMARKS_FILE).open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            parent_id = row["parent_id"]
            while parent_id not in by_id and parent_id.count(".") > 2:  # on remonte jusqu'à la commune au plus
                parent_id = parent_id.rpartition(".")[0]
            if parent_id not in by_id:
                raise ValueError(f"{row['id']} ({row['name']}) : parent_id {row['parent_id']!r} absent du référentiel")
            landmarks.append(PrecisePlace(row["id"], row["name"], by_id[parent_id],
                                      tuple(a for a in (row.get("aliases") or "").split("|") if a)))
    return landmarks


def load_finer(level: str = DEFAULT_LEVEL, path: Path | None = None) -> list[PrecisePlace]:
    """Arrondissements et quartiers, rapportés à leur commune. Au niveau commune seulement."""
    if level != "commune":
        return []
    everything = load("quartier", path or PLACES_FILE)
    communes = {p.id: p for p in everything if p.level == "commune"}
    return [PrecisePlace(p.id, display_name(p.name), communes[".".join(p.id.split(".")[:3])], (), p.level)
            for p in everything if p.level in ("arrondissement", "quartier")]


def display_name(name: str) -> str:
    """Nom de la source, en capitales, sous une forme lisible : « AKPAKPA DODOME » -> « Akpakpa Dodome »."""
    return re.sub(r"(^|[\s-])(\w)", lambda m: m.group(1) + m.group(2).upper(), name.lower())
