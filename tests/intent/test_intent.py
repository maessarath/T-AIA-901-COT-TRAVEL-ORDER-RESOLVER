"""Étape 5 : rejoue les paires tests/intent/in_XX.json -> out_XX.json."""
import json
from pathlib import Path

import pytest

from pipeline.intent import run
from pipeline.intent.classifier import get_classifier

HERE = Path(__file__).parent

# Décision attendue pour chaque paire, fixée par nous selon la définition du dataset v2
# (et non par le modèle) : regen_tests.py ne peut donc pas « graver » une erreur du modèle.
# None = erreur INTERNAL_ERROR attendue (texte vide).
EXPECTED_IS_TRIP = {
    "in_01": True,   # I want to go to Parakou from Cotonou.
    "in_02": True,   # How can I get to Natitingou from Parakou?
    "in_03": True,   # I would like to go from Porto-Novo to Abomey tomorrow morning.
    "in_04": False,  # What will the weather be like tomorrow?
    "in_05": False,  # I live in Cotonou.
    "in_06": True,   # I want to go to Parakou. (destination seule)
    "in_07": None,   # texte vide
    "in_08": True,   # chemin le plus rapide, avec une heure
    "in_09": True,   # durée vers un lieu précis (gare)
    "in_10": True,   # fautes de frappe, saisie directe en anglais
    "in_11": False,  # négation
    "in_12": False,  # horaires
    "in_13": False,  # paiement d'un billet
    "in_14": False,  # existence d'une ligne
    "in_15": False,  # événement avec une ville et une heure
    "in_16": False,  # phrase adressée à un tiers, question d'horaire
}

# Les sorties attendues dépendent du modèle : sans lui (torch absent, pas de réseau au premier
# lancement), on saute ces tests avec la raison, au lieu de les faire échouer.
try:
    get_classifier()
except Exception as exc:  # noqa: BLE001
    pytest.skip(f"classifieur indisponible : {type(exc).__name__}: {exc}", allow_module_level=True)
CASES = sorted(HERE.glob("in_*.json"))


@pytest.mark.parametrize("in_file", CASES, ids=lambda p: p.stem)
def test_expected_decision(in_file):
    out = run(json.loads(in_file.read_text(encoding="utf-8")))
    expected = EXPECTED_IS_TRIP[in_file.stem]
    if expected is None:
        assert out["error"]["code"] == "INTERNAL_ERROR"
    else:
        assert out["intent"]["is_trip"] is expected, out["translation_en"]["text"]


@pytest.mark.parametrize("in_file", CASES, ids=lambda p: p.stem)
def test_example_pair(in_file):
    req = json.loads(in_file.read_text(encoding="utf-8"))
    expected = json.loads((HERE / in_file.name.replace("in_", "out_")).read_text(encoding="utf-8"))
    assert run(req) == expected


def test_at_least_five_pairs_with_an_error_case():
    outs = [json.loads((HERE / p.name.replace("in_", "out_")).read_text(encoding="utf-8")) for p in CASES]
    assert len(outs) >= 5
    assert any(o["status"] == "error" for o in outs)


def test_only_intent_block_is_written():
    req = json.loads(CASES[0].read_text(encoding="utf-8"))
    before = {k: v for k, v in req.items() if k not in ("intent", "status", "error")}
    out = run(json.loads(CASES[0].read_text(encoding="utf-8")))
    assert {k: v for k, v in out.items() if k not in ("intent", "status", "error")} == before
