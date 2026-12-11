"""Tests de l'étape 8 · Positions."""
import json
import socket
from pathlib import Path

import pytest

import pipeline.geodata as geodata
from pipeline.geodata.table import place_row, write_places
from pipeline.positions import run


@pytest.fixture
def table(tmp_path, monkeypatch):
    """Petite table de localités à la place de data/places_benin.csv."""
    rows = [
        place_row(1, {"name": "Cotonou", "place": "city"}, 6.37, 2.39),
        place_row(2, {"name": "Parakou", "place": "city"}, 9.34, 2.63),
        place_row(3, {"name": "Bohicon", "place": "city"}, 7.18, 2.07),
        place_row(2, {"name": "Ahouanmè", "place": "village"}, 7.10, 2.10),
        place_row(9, {"name": "Ahouanmè", "place": "town"}, 6.90, 2.20),
        place_row(7, {"name": "Gbéto", "place": "village"}, 7.00, 2.00),
        place_row(4, {"name": "Gbéto", "place": "village"}, 7.50, 2.50),
    ]
    path = tmp_path / "places.csv"
    write_places(rows, path)
    meta = tmp_path / "meta.json"
    meta.write_text('{"map_date": "2026-12-11"}', encoding="utf-8")
    monkeypatch.setattr(geodata, "PLACES_FILE", path)
    monkeypatch.setattr(geodata, "META_FILE", meta)
    geodata.places.cache_clear()
    geodata.places_meta.cache_clear()
    yield path
    geodata.places.cache_clear()
    geodata.places_meta.cache_clear()


def request(departure, destination, via=()):
    return {"id": "req-test", "status": "running", "error": None, "trace": [],
            "normalized": {"departure": departure, "destination": destination, "via": list(via)}}


def test_cadrage_example(table):
    req = run(request("Cotonou", "Parakou"))
    assert req["status"] == "running"
    assert req["positions"]["Cotonou"] == {"lat": 6.37, "lon": 2.39}
    assert req["positions"]["Parakou"] == {"lat": 9.34, "lon": 2.63}
    assert req["positions"]["meta"]["map_date"] == "2026-12-11"


def test_via_included(table):
    req = run(request("Cotonou", "Parakou", via=["Bohicon"]))
    assert {k for k in req["positions"] if k != "meta"} == {"Cotonou", "Bohicon", "Parakou"}


def test_homonym_rank(table):
    req = run(request("Cotonou", "Ahouanmè"))
    assert req["positions"]["Ahouanmè"] == {"lat": 6.90, "lon": 2.20}
    picked = req["positions"]["meta"]["picked"]["Ahouanmè"]
    assert picked == {"osm_id": 9, "place": "town", "candidates": 2}


def test_homonym_same_type_smallest_id(table):
    req = run(request("Cotonou", "Gbéto"))
    assert req["positions"]["Gbéto"] == {"lat": 7.50, "lon": 2.50}
    assert req["positions"]["meta"]["picked"]["Gbéto"]["osm_id"] == 4


def test_unknown_place(table):
    req = run(request("Cotonou", "Lyon"))
    assert req["status"] == "error"
    assert req["error"] == {"code": "UNKNOWN_PLACE", "step": 8,
                            "message": "No position for 'Lyon'.", "details": {"place": "Lyon"}}


def test_exact_match_only(table):
    req = run(request("cotonou", "Parakou"))
    assert req["error"]["code"] == "UNKNOWN_PLACE"


def test_missing_name_is_unknown_place(table):
    req = run({"id": "req-test", "status": "running", "error": None, "trace": []})
    assert req["status"] == "error"
    assert req["error"]["code"] == "UNKNOWN_PLACE"
    assert req["error"]["step"] == 8


def test_missing_table_is_internal_error(table, monkeypatch, tmp_path):
    monkeypatch.setattr(geodata, "PLACES_FILE", tmp_path / "absent.csv")
    geodata.places.cache_clear()
    req = run(request("Cotonou", "Parakou"))
    assert req["error"]["code"] == "INTERNAL_ERROR"
    assert req["error"]["step"] == 8
    assert "python -m pipeline.geodata build" in req["error"]["message"]


def test_duplicate_name_single_entry(table):
    req = run(request("Cotonou", "Parakou", via=["Cotonou"]))
    assert req["status"] == "running"
    assert list(req["positions"]) == ["Cotonou", "Parakou", "meta"]


def test_no_network(table, monkeypatch):
    def no_socket(*args, **kwargs):
        raise AssertionError("network access during a request")

    monkeypatch.setattr(socket, "socket", no_socket)
    req = run(request("Cotonou", "Parakou"))
    assert req["status"] == "running"


EXAMPLES = sorted((Path(__file__).parent / "positions").glob("in_*.json"))


@pytest.mark.parametrize("in_file", EXAMPLES, ids=lambda p: p.stem)
def test_example_pairs(in_file):
    geodata.places.cache_clear()
    geodata.places_meta.cache_clear()
    expected = json.loads(in_file.with_name(in_file.name.replace("in_", "out_")).read_text(encoding="utf-8"))
    assert run(json.loads(in_file.read_text(encoding="utf-8"))) == expected


@pytest.mark.parametrize("normalized", [
    "Cotonou",
    {"departure": "Cotonou", "destination": "Parakou", "via": [["Bohicon"]]},
    {"departure": 12, "destination": "Parakou", "via": []},
], ids=["normalized-str", "via-nested-list", "name-int"])
def test_malformed_normalized_does_not_raise(table, normalized):
    req = run({"id": "req-test", "status": "running", "error": None, "trace": [], "normalized": normalized})
    assert req["status"] == "error"
    assert req["error"]["code"] == "UNKNOWN_PLACE"
    assert req["error"]["step"] == 8


def test_corrupt_table_is_internal_error(table):
    table.write_text("name,name_fr,alt_names,place,lat,lon,osm_id\nCotonou,,,city,abc,2.39,1\n", encoding="utf-8")
    geodata.places.cache_clear()
    req = run(request("Cotonou", "Parakou"))
    assert req["error"]["code"] == "INTERNAL_ERROR"
    assert req["error"]["step"] == 8


def test_corrupt_meta_is_internal_error(table, monkeypatch, tmp_path):
    bad = tmp_path / "bad_meta.json"
    bad.write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(geodata, "META_FILE", bad)
    geodata.places_meta.cache_clear()
    req = run(request("Cotonou", "Parakou"))
    assert req["error"]["code"] == "INTERNAL_ERROR"


def test_via_as_single_string_is_one_stop(table):
    req = request("Cotonou", "Parakou")
    req["normalized"]["via"] = "Bohicon"
    req = run(req)
    assert req["status"] == "running"
    assert "Bohicon" in req["positions"]
