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
from pathlib import Path

from pipeline.contract import ROOT
from pipeline.intent import config


class KeywordClassifier:
    """Repérage de mots-clés, sans modèle. Gardé comme solution de secours (BACKEND = "keywords").

    Les mots-clés couvrent le français et l'anglais.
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


class TransformerClassifier:
    """DistilBERT fine-tuné (classification de séquence, classes « not_trip » et « trip »).

    Le tokenizer et les poids sont chargés une seule fois, à la création de l'objet :
    depuis MODEL_DIR s'il contient un modèle, sinon depuis Hugging Face Hub à la version figée.
    Le Hub met les fichiers en cache sur la machine : seul le tout premier lancement télécharge.
    """

    name = "distilbert"

    def __init__(self):
        # Imports ici : le classifieur à mots-clés reste utilisable sans torch ni transformers.
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        local_dir = ROOT / config.MODEL_DIR
        if (local_dir / "config.json").is_file():
            source, kwargs = str(local_dir), {}
            self.meta = {"source": f"local:{config.MODEL_DIR}"}
        else:
            source, kwargs = config.MODEL_REPO, {"revision": config.MODEL_REVISION}
            self.meta = {"source": f"{config.MODEL_REPO}@{config.MODEL_REVISION}"}

        self._torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(source, **kwargs)
        self.model = AutoModelForSequenceClassification.from_pretrained(source, **kwargs).eval()
        self._trip_id = self.model.config.label2id.get("trip", 1)

    def predict(self, text: str) -> tuple[bool, float]:
        enc = self.tokenizer(text, truncation=True, max_length=config.MAX_LENGTH, return_tensors="pt")
        with self._torch.no_grad():
            probs = self.model(**enc).logits.softmax(dim=-1)[0]
        p_trip = float(probs[self._trip_id])
        is_trip = p_trip >= config.THRESHOLD
        return is_trip, p_trip if is_trip else 1.0 - p_trip


_BACKENDS = {
    "keywords": KeywordClassifier,
    "transformer": TransformerClassifier,
}


@lru_cache(maxsize=1)
def get_classifier():
    """Charge le classifieur actif une seule fois, puis le réutilise pour chaque requête."""
    try:
        backend = _BACKENDS[config.BACKEND]
    except KeyError:
        raise ValueError(f"Unknown intent backend: {config.BACKEND!r}") from None
    return backend()
