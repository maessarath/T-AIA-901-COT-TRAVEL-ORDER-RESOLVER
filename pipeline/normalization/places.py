"""Référentiel des lieux du Bénin pour l'étape 7 : départements, communes, arrondissements, quartiers.

Fichier : data/places_benin.csv, produit par build_places.py à partir de deux sources :
    départements et communes      HDX COD-AB Bénin (UN SALB / FAO, 2023, CC BY-IGO) : noms officiels accentués
    arrondissements et quartiers  leplutonien/decoupage_territorial_benin (2017, GPL-3.0), non officiel

Le niveau choisi (TOR_PLACE_LEVEL) est le niveau le plus fin reconnu : les niveaux plus larges restent
reconnus. Au niveau « commune » (défaut), on reconnaît les départements et les communes.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from pipeline.contract import DATA_DIR

PLACES_FILE = DATA_DIR / "places_benin.csv"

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
