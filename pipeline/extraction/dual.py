"""Double lecture : la phrase traduite en anglais ET la phrase d'origine (français ou anglais).

Pourquoi : la traduction automatique (étape 4, NLLB-200) détruit environ 11 % des noms de lieux, mesuré par
translate_test.py : « Savè » → *savvy*, « Covè » → *bay*, « Collines » → *the hills*, « Kétou » → *Ketu*, et
« Orléans » disparaît. Aucune extraction ne retrouve un lieu effacé. Mais le modèle lit aussi le français : quand la
langue d'origine est le français (ou l'anglais), on extrait aussi de transcription.text et l'on préfère les lieux
trouvés dans l'original, avec leur orthographe exacte. Le contrat est respecté : l'étape lit d'autres blocs, elle
n'écrit que le sien. Pour le fongbe (non appris par le modèle), seule la phrase traduite est lue.
"""
from __future__ import annotations


class DualReadExtractor:
    name = "dual"
    uses_source = True

    def __init__(self, base=None):
        if base is None:
            from .hybrid import HybridExtractor
            base = HybridExtractor()
        self.base = base

    def extract(self, text: str, source: str | None = None) -> dict:
        res = self.base.extract(text)
        if not source or source.strip() == text.strip():
            return res
        src = self.base.extract(source)
        out = dict(res)
        read_from = {}
        for slot in ("departure", "destination"):
            if src[slot]:
                out[slot] = src[slot]
                read_from[slot] = "original"
            elif res[slot]:
                read_from[slot] = "translation"
        if src["via"]:
            out["via"] = src["via"]
        out["spans"] = list(res.get("spans", [])) + [dict(s, read="original") for s in src.get("spans", [])]
        out["read_from"] = read_from
        return out
