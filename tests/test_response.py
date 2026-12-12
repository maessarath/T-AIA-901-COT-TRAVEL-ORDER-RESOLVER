"""Rédaction de la réponse : paires d'exemples, règle des distances, marqueurs <LOC_n>."""
import json
from pathlib import Path

import pytest

import pipeline.response as response
from pipeline import messages
from pipeline.contract import new_request

PAIRS = Path(__file__).parent / "response"
PAIR_IDS = sorted(p.stem[3:] for p in PAIRS.glob("in_*.json"))


@pytest.mark.parametrize("pair", PAIR_IDS)
def test_example_pairs(pair):
    given = json.loads((PAIRS / f"in_{pair}.json").read_text(encoding="utf-8"))
    expected = json.loads((PAIRS / f"out_{pair}.json").read_text(encoding="utf-8"))
    assert response.run(given) == expected


def test_at_least_five_pairs_with_an_error():
    outs = [json.loads((PAIRS / f"out_{p}.json").read_text(encoding="utf-8")) for p in PAIR_IDS]
    assert len(outs) >= 5 and any(o["status"] == "error" for o in outs)


# ---------------------------------------------------------------------- règle des distances
@pytest.mark.parametrize("km, expected", [
    (0, "very close"),
    (0.014, "very close"),             # 14 m -> 10 m
    (0.015, "about 20 metres"),        # 15 m -> 20 m : arrondi d'abord
    (0.018, "about 20 metres"),        # exemple du registre
    (0.0949, "about 90 metres"),
    (0.095, "about 100 metres"),       # 95 m -> 100 m, pas de 10 m
    (0.124, "about 100 metres"),
    (0.125, "about 150 metres"),       # pas de 50 m
    (0.974, "about 950 metres"),
    (0.975, "about 1 km"),
    (0.98, "about 1 km"),              # exemple du registre : 980 m -> 1000 m
    (1.24, "about 1 km"),
    (1.25, "about 1.5 km"),            # pas de 0,5 km
    (9.74, "about 9.5 km"),
    (9.75, "about 10 km"),
    (10.4, "about 10 km"),             # pas de 1 km
    (10.5, "about 11 km"),
    (415, "about 415 km"),
])
def test_format_distance(km, expected):
    assert response.format_distance(km) == expected


DEPARTURE = response.departure_time("2026-12-11T09:02:00Z")  # 10:02 au Bénin


def test_route_sentence_cites_every_node_and_the_arrival():
    path = ["Cotonou", "Abomey-Calavi", "Allada", "Bohicon"]
    arrival = response.arrival_time(DEPARTURE, 133, 60)
    assert response.route_sentence(path, 133, DEPARTURE, arrival, 60) == (
        "Your route: Cotonou, Abomey-Calavi, Allada, Bohicon. The estimated total distance is about 133 km. "
        "If you leave now (10:02), you will arrive around 12:15 on 11/12/2026, at an average speed of 60 km/h.")


def test_very_close_destination_sentence():
    text = response.route_sentence(["Cotonou", "Cotonou"], 0.01, DEPARTURE, DEPARTURE, 60)
    assert "The destination is very close." in text and "distance is very close" not in text


def test_departure_is_benin_time_to_the_minute():
    assert response.departure_time("2026-12-11T09:02:59Z").isoformat() == "2026-12-11T10:02:00+01:00"
    assert response.departure_time("2026-12-11T23:30:00Z").strftime("%d/%m/%Y %H:%M") == "12/12/2026 00:30"


def test_departure_falls_back_to_now():
    assert response.departure_time(None).tzinfo is response.BENIN_TIME
    assert response.departure_time("pas une date").tzinfo is response.BENIN_TIME


@pytest.mark.parametrize("km, speed, expected", [
    (60, 60, "11/12/2026 11:02"),
    (0.5, 60, "11/12/2026 10:03"),      # 30 s : la demi-minute est arrondie vers le haut
    (0.4, 60, "11/12/2026 10:02"),      # 24 s
    (900, 60, "12/12/2026 01:02"),      # on change de jour : la date d'arrivée suit
    (15, 15, "11/12/2026 11:02"),
])
def test_arrival_time(km, speed, expected):
    assert response.arrival_time(DEPARTURE, km, speed).strftime("%d/%m/%Y %H:%M") == expected


def test_speed_setting():
    assert response.speed_from_env(None) == response.DEFAULT_SPEED_KMH == 60
    assert response.speed_from_env("45.5") == 45.5
    for bad in ("0", "-10", "vite", "nan"):
        with pytest.raises(ValueError):
            response.speed_from_env(bad)


def test_answer_meta_keeps_canonical_values():
    req = {"created_at": "2026-12-11T09:02:00Z", "error": None,
           "route": {"path": ["Cotonou", "Ouidah"], "distance_km": 42}}
    meta = response.run(req)["answer"]["meta"]
    assert meta == {"departure_time": "2026-12-11T10:02:00+01:00", "arrival_time": "2026-12-11T10:44:00+01:00",
                    "average_speed_kmh": 60.0}


# ---------------------------------------------------------------------- run() ne lève jamais
@pytest.mark.parametrize("error", [{"code": "SOMETHING_NEW"}, {"code": None}, {}])
def test_unknown_error_code_gives_generic_message(error):
    req = new_request({"type": "text", "text": "-"})
    req["error"] = error or {"code": "INTERNAL_ERROR"}
    assert response.run(req)["answer"]["text_en"] == messages.error_message("INTERNAL_ERROR")


def test_missing_route_gives_generic_message():
    req = response.run(new_request({"type": "text", "text": "-"}))
    assert req["answer"]["text_en"] == messages.error_message("INTERNAL_ERROR")


# ---------------------------------------------------------------------- marqueurs <LOC_n>
def test_mask_places_numbers_by_appearance_and_keeps_compound_names():
    text = "Your route: Abomey-Calavi, Abomey, Cotonou, Abomey (about 120 km)."
    masked, loc_map = response.mask_places(text, ["Abomey", "Cotonou", "Abomey-Calavi"])
    assert masked == "Your route: <LOC_1>, <LOC_2>, <LOC_3>, <LOC_2> (about 120 km)."
    assert loc_map == {"<LOC_1>": "Abomey-Calavi", "<LOC_2>": "Abomey", "<LOC_3>": "Cotonou"}


def test_unmask_places_restores_names_even_if_markers_are_altered():
    loc_map = {"<LOC_1>": "Cotonou", "<LOC_2>": "Dassa-Zoumè"}
    translated = "« … » < LOC_1 > « … » <loc_2> « … » <LOC_9>"
    assert response.unmask_places(translated, loc_map) == "« … » Cotonou « … » Dassa-Zoumè « … » <LOC_9>"


def test_mask_without_places_is_identity():
    assert response.mask_places("I did not understand.", []) == ("I did not understand.", {})
