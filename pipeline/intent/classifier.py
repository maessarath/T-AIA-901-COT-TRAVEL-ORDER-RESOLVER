"""Classifieurs de l'étape 5.

Chaque classifieur expose la même interface :

    name: str
    predict(text: str) -> tuple[bool, float]
        is_trip : la phrase est-elle une demande de trajet ?
        score   : confiance dans la décision prise (et non probabilité « trajet »),
                  conformément au cas 4 du cadrage : {"is_trip": false, "score": 0.95}.

Le module (``__init__.py``) ne connaît que cette interface : on remplace le classifieur
sans toucher au contrat ni à l'intégration.
"""
from __future__ import annotations

import re
from functools import lru_cache

from pipeline.intent import config


class KeywordClassifier:
    """MODULE FACTICE : repérage de mots-clés. À remplacer par le classifieur retenu.

    Tant que la traduction est factice, le texte peut encore être en français :
    les mots-clés couvrent les deux langues.
    """

    name = "keywords"
    stub = True

    _TRIP_WORDS = {
        "go", "get", "travel", "trip", "route", "from", "train", "bus", "ticket", "leave", "reach",
        "aller", "rendre", "voyage", "trajet", "depuis", "vers", "partant", "billet", "rejoindre", "itinéraire",
    }

    def predict(self, text: str) -> tuple[bool, float]:
        words = set(re.findall(r"[\wÀ-ÿ']+", text.lower()))
        is_trip = len(words & self._TRIP_WORDS) >= 1
        return is_trip, 0.9 if is_trip else 0.8


_BACKENDS = {
    "keywords": KeywordClassifier,
}


@lru_cache(maxsize=1)
def get_classifier():
    """Charge le classifieur actif une seule fois, puis le réutilise pour chaque requête."""
    try:
        return _BACKENDS[config.BACKEND]()
    except KeyError:
        raise ValueError(f"Unknown intent backend: {config.BACKEND!r}") from None
