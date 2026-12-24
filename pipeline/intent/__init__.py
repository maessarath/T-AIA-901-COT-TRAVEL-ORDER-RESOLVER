"""Étape 5 · Est-ce un trajet ? (Ruth).

Lit : ``translation_en.text``.
Écrit : ``intent`` = {"is_trip", "score", "meta"}.
Erreurs : NOT_TRIP (et INTERNAL_ERROR en cas d'échec imprévu).

Le classifieur utilisé est choisi dans ``config.py`` et défini dans ``classifier.py``.
"""
from __future__ import annotations

from pipeline.contract import ErrorCode, Step, fail


def run(req: dict) -> dict:
    try:
        from pipeline.intent.classifier import get_classifier

        text = ((req.get("translation_en") or {}).get("text") or "").strip()
        if not text:
            # Ne devrait pas arriver : les étapes 1, 3 et 4 arrêtent le parcours avant.
            return fail(req, ErrorCode.INTERNAL_ERROR, Step.INTENT, "Empty text received by intent step.")

        clf = get_classifier()
        is_trip, score = clf.predict(text)
        meta = {"model": clf.name, **getattr(clf, "meta", {})}
        if getattr(clf, "stub", False):
            meta["stub"] = True
        req["intent"] = {"is_trip": bool(is_trip), "score": round(float(score), 2), "meta": meta}

        if not is_trip:
            return fail(req, ErrorCode.NOT_TRIP, Step.INTENT, "No trip request detected.")
        return req
    except Exception as exc:  # pas d'exception qui remonte, même en lancement isolé
        return fail(req, ErrorCode.INTERNAL_ERROR, Step.INTENT, f"{type(exc).__name__}: {exc}")
