"""Tests de bout en bout : les six cas d'usage du document de cadrage (chapitre 6)."""
import io

import pytest

import pipeline.language as language
import pipeline.output as output
from pipeline.contract import new_request
from pipeline.orchestrator import Orchestrator


@pytest.fixture
def orch(monkeypatch):
    # Pas d'audio pendant les tests, affichage dans un tampon.
    real_run = output.run
    monkeypatch.setattr(output, "run", lambda req, play=True: real_run(req, play=False, stream=io.StringIO()))
    return Orchestrator(play_audio=False)


def text_request(text):
    return new_request({"type": "text", "source": "arg", "text": text})


def test_french_text_route(orch):
    req = orch.handle(text_request("Je voudrais aller de Porto-Novo à Abomey demain matin."))
    assert req["status"] == "done"
    assert req["language"]["code"] == "fra"
    assert req["transcription"]["skipped"] is True
    normalized = {k: req["normalized"][k] for k in ("departure", "destination", "via")}
    assert normalized == {"departure": "Porto-Novo", "destination": "Abomey", "via": []}
    assert req["route"]["path"][0] == "Porto-Novo" and req["route"]["path"][-1] == "Abomey"
    assert req["answer"]["lang"] == "fra"
    assert req["output"]["displayed"] is True


def test_english_text_skips_translations(orch):
    req = orch.handle(text_request("How can I get to Natitingou from Parakou?"))
    assert req["status"] == "done"
    assert req["translation_en"]["skipped"] is True
    assert req["answer"]["skipped"] is True
    assert req["route"]["path"] == ["Parakou", "Djougou", "Natitingou"]


def test_not_a_trip(orch):
    req = orch.handle(text_request("Quel temps fera-t-il demain à Cotonou ?"))
    assert req["status"] == "error"
    assert req["error"]["code"] == "NOT_TRIP"
    assert "trip request" in req["answer"]["text_en"]
    assert "speech" in req


def test_unknown_place_outside_benin(orch):
    req = orch.handle(text_request("Je veux aller de Cotonou à Lyon."))
    assert req["error"]["code"] == "UNKNOWN_PLACE"
    assert req["error"]["details"]["place"] == "Lyon"
    assert "Lyon" in req["answer"]["text_en"]


def test_unsupported_language(orch, monkeypatch):
    monkeypatch.setattr(language, "_detect", lambda inp: language.make_block("yor", 0.91, "test"))
    req = orch.handle(text_request("Mo fẹ́ lọ sí Parakou"))
    assert req["error"]["code"] == "UNSUPPORTED_LANG"
    assert req["answer"]["lang"] == "multi"
    assert "Yoruba" in req["answer"]["text"]
    assert "translation_en" not in req


def test_uncertain_language_then_user_choice(orch, monkeypatch):
    monkeypatch.setattr(language, "_detect", lambda inp: language.make_block("fon", 0.40, "test"))
    req = orch.handle(text_request("Je voudrais aller de Cotonou à Parakou"), choose_language=lambda r: "fra")
    assert req["status"] == "done"
    assert req["language"]["method"] == "user"


def test_empty_input(orch):
    req = orch.handle(text_request("   "))
    assert req["error"]["code"] == "EMPTY_INPUT"
    assert req["answer"]["lang"] == "multi"


def test_trace_records_each_step(orch):
    req = orch.handle(text_request("Je voudrais aller de Cotonou à Parakou"))
    steps = [t["step"] for t in req["trace"]]
    assert steps[:3] == ["input", "language", "transcription"]
    assert steps[-1] == "output"
