"""Extracteur hybride : le Transformer décide ; les règles complètent une case qu'il laisse vide.

Une case vide n'est complétée que si les règles y placent une commune connue de la liste
(resources/communes_benin.txt) : un mot inconnu trouvé par les règles ne remplace jamais
l'avis du modèle. Gardé seulement si le benchmark montre un gain.
"""
from __future__ import annotations

from .rules import RuleExtractor
from .text_utils import fold
from .transformer_ner import TransformerExtractor


class HybridExtractor:
    name = "hybrid"

    def __init__(self, model=None, rules=None):
        self.model = model or TransformerExtractor()
        self.rules = rules or RuleExtractor()

    def _known(self, value: str | None) -> bool:
        return bool(value) and tuple(fold(value).split()) in self.rules.places

    def extract(self, text: str) -> dict:
        result = self.model.extract(text)
        if result["departure"] and result["destination"]:
            return result
        backup = self.rules.extract(text)
        taken = {fold(v) for v in (result["departure"], result["destination"], *result["via"]) if v}
        for slot in ("departure", "destination"):
            value = backup[slot]
            if not result[slot] and self._known(value) and fold(value) not in taken:
                result[slot] = value
                taken.add(fold(value))
                result["spans"] = result["spans"] + [
                    dict(s, source="rules") for s in backup["spans"] if s["text"] == value]
        return result
