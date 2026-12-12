"""Étape 6 · Départ et destination (Mériadeck).

Lit     : translation_en.text (phrase en anglais)
Écrit   : places = {"departure", "destination", "via", "meta"}, noms tels qu'ils apparaissent dans la phrase
Erreurs : MISSING_PLACE (départ ou destination absent) ; INTERNAL_ERROR (texte absent)

Une ville hors du Bénin (« Lyon ») est rendue telle quelle : c'est la normalisation
(étape 7) qui la refuse avec UNKNOWN_PLACE.

Extracteurs, choisis par la variable EXTRACTION_BACKEND :
    rules        règles + liste des communes (défaut, aucune dépendance)
    spacy        reconnaissance d'entités spaCy entraînée sur nos étiquettes DEP / ARR / VIA
    transformer  XLM-RoBERTa fine-tuné en classification de mots
    transformer_int8  le même, quantifié en entiers 8 bits (moins de mémoire, plus rapide sur CPU)
    hybrid       transformer, complété par les règles quand il laisse une case vide
    dual         hybrid, lu sur la phrase traduite ET sur la phrase d'origine (français ou anglais)
Si le modèle demandé n'est pas disponible (bibliothèque absente, modèle non entraîné),
le module prend la base de règles et l'indique dans places.meta.fallback.
"""
from __future__ import annotations

import os

from pipeline.contract import ErrorCode, Step, fail

BLOCK = "places"
DEFAULT_BACKEND = "rules"
SOURCE_LANGS = ("fra", "eng")  # langues d'origine que le modèle sait lire (double lecture)
BACKENDS = ("rules", "spacy", "transformer", "transformer_raw", "transformer_int8", "hybrid", "dual", "spacy_pretrained")

_cache: dict[str, object] = {}
_fallback_reason: dict[str, str] = {}


def load_extractor(name: str):
    """Charge un extracteur par son nom (sans repli : lève une exception s'il est indisponible)."""
    if name == "rules":
        from .rules import RuleExtractor
        return RuleExtractor()
    if name == "spacy":
        from .spacy_ner import SpacyExtractor
        return SpacyExtractor()
    if name == "spacy_pretrained":
        from .spacy_ner import PretrainedSpacyExtractor
        return PretrainedSpacyExtractor()
    if name == "transformer":
        from .transformer_ner import TransformerExtractor
        return TransformerExtractor()
    if name == "transformer_raw":
        from .transformer_ner import TransformerExtractor
        return TransformerExtractor(repair=False)
    if name == "transformer_int8":
        from .transformer_ner import TransformerExtractor
        return TransformerExtractor(quantize=True)
    if name == "dual":
        from .dual import DualReadExtractor
        return DualReadExtractor()
    if name == "hybrid":
        from .hybrid import HybridExtractor
        return HybridExtractor()
    raise ValueError(f"Unknown extraction backend {name!r}: expected one of {', '.join(BACKENDS)}")


def get_extractor(name: str | None = None):
    """Extracteur demandé, chargé une seule fois ; la base de règles s'il est indisponible."""
    name = (name or os.environ.get("EXTRACTION_BACKEND") or DEFAULT_BACKEND).strip().lower()
    if name not in _cache:
        try:
            _cache[name] = load_extractor(name)
        except Exception as exc:  # bibliothèque absente, modèle non entraîné, nom inconnu
            _fallback_reason[name] = f"{name} unavailable ({type(exc).__name__}: {exc}); rules used"
            _cache[name] = _cache.get(DEFAULT_BACKEND) or load_extractor(DEFAULT_BACKEND)
    return _cache[name], _fallback_reason.get(name)


def run(req: dict, extractor=None) -> dict:
    """Ajoute le bloc places à l'objet de requête et le renvoie. Ne lève jamais d'exception."""
    req[BLOCK] = {"departure": None, "destination": None, "via": []}
    try:
        text = ((req.get("translation_en") or {}).get("text") or "").strip()
        if not text:
            return fail(req, ErrorCode.INTERNAL_ERROR, Step.EXTRACTION, "translation_en.text is missing or empty.")

        fallback = None
        if extractor is None:
            extractor, fallback = get_extractor()
        if getattr(extractor, "uses_source", False):
            # double lecture : aussi la phrase d'origine quand le modèle connaît sa langue (dual.py)
            lang = (req.get("language") or {}).get("code")
            source = (req.get("transcription") or {}).get("text") if lang in SOURCE_LANGS else None
            result = extractor.extract(text, source=source)
        else:
            result = extractor.extract(text)
        meta = {"backend": extractor.name, "spans": result.get("spans", [])}
        if result.get("read_from"):
            meta["read_from"] = result["read_from"]
        if fallback:
            meta["fallback"] = fallback
        req[BLOCK] = {"departure": result["departure"], "destination": result["destination"],
                      "via": result["via"], "meta": meta}

        missing = [k for k in ("departure", "destination") if not result[k]]
        if missing:
            return fail(req, ErrorCode.MISSING_PLACE, Step.EXTRACTION, "Missing " + " and ".join(missing) + ".",
                        missing=missing)
        return req
    except Exception as exc:  # aucune exception ne doit remonter à l'orchestrateur
        return fail(req, ErrorCode.INTERNAL_ERROR, Step.EXTRACTION, f"{type(exc).__name__}: {exc}")
