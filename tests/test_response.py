"""Rédaction de la réponse : paires d'exemples, règle des distances, balises <LOC_identifiant>."""
import json
from pathlib import Path

import pytest

import pipeline.response as response
from pipeline import messages
from pipeline.contract import new_request

PAIRS = Path(__file__).parent / "response"
PAIR_IDS = sorted(p.stem[3:] for p in PAIRS.glob("in_*.json"))
TEST_PLACES = PAIRS / "places_test.csv"  # extrait de data/places_benin.csv : identifiants réels


@pytest.fixture(autouse=True)
def test_referential(monkeypatch):
    """Les balises ne dépendent pas de la présence du référentiel complet sur la branche."""
    monkeypatch.setattr(response, "PLACES_FILE", TEST_PLACES)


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
    assert [p["id"] for p in meta.pop("places")] == ["BEN.008.001", None]  # Ouidah : absente de l'extrait de test
    assert meta == {"same_city": False, "departure_time": "2026-12-11T10:02:00+01:00", "arrival_time": "2026-12-11T10:44:00+01:00",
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


# ---------------------------------------------------------------------- balises <LOC_identifiant>
def test_mask_places_tags_each_place_with_its_id_and_keeps_compound_names():
    text = "Your route: Abomey-Calavi, Abomey, Cotonou, Abomey (about 120 km)."
    masked, untagged = response.mask_places(text, ["Abomey", "Cotonou", "Abomey-Calavi"])
    assert masked == ("Your route: <LOC_BEN.003.001>, <LOC_BEN.012.001>, <LOC_BEN.008.001>, <LOC_BEN.012.001> "
                      "(about 120 km).")
    assert untagged == []


def test_place_without_id_stays_in_clear():
    masked, untagged = response.mask_places("Your route: Cotonou, Godomey.", ["Cotonou", "Godomey"])
    assert masked == "Your route: <LOC_BEN.008.001>, Godomey."
    assert untagged == ["Godomey"]


def test_unmask_places_restores_official_names_even_if_tags_are_altered():
    translated = ("« … » < LOC_BEN.008.001 > « … » <loc_ben_005_002> « … » <LOC_BEN. 004. 005> "
                  "« … » <LOC_BEN.099.001>")
    assert response.unmask_places(translated) == "« … » Cotonou « … » Dassa-Zoumè « … » Parakou « … » <LOC_BEN.099.001>"


def test_route_answer_round_trip():
    req = json.loads((PAIRS / "in_01.json").read_text(encoding="utf-8"))
    answer = response.run(req)["answer"]
    assert "<LOC_BEN.005.002>" in answer["text_en_masked"] and "Dassa-Zoumè" not in answer["text_en_masked"]
    assert response.unmask_places(answer["text_en_masked"]) == answer["text_en"]


def test_error_answer_is_not_tagged():
    req = json.loads((PAIRS / "in_03.json").read_text(encoding="utf-8"))
    answer = response.run(req)["answer"]
    assert answer["text_en_masked"] == answer["text_en"]


def test_mask_without_places_is_identity():
    assert response.mask_places("I did not understand.", []) == ("I did not understand.", [])


def test_place_ids_keep_the_coarsest_level_and_skip_homonyms(tmp_path):
    places = tmp_path / "places.csv"
    places.write_text("id,level,name,department,commune,arrondissement,aliases\n"
                      "BEN.006,departement,Mono,Mono,,,\n"
                      "BEN.006.009,commune,Mono,Mono,Mono,,\n"
                      "BEN.001.001,commune,Homonyme,Alibori,Homonyme,,\n"
                      "BEN.002.001,commune,Homonyme,Atacora,Homonyme,,\n"
                      "BEN.006.009.001,arrondissement,FIN,Mono,Mono,,\n", encoding="utf-8")
    assert response.place_ids(places) == {"Mono": "BEN.006"}
    assert response.names_by_id(places)["BEN.002.001"] == "Homonyme"


def test_missing_referential_means_no_tags(tmp_path, monkeypatch):
    monkeypatch.setattr(response, "PLACES_FILE", tmp_path / "absent.csv")
    req = json.loads((PAIRS / "in_01.json").read_text(encoding="utf-8"))
    answer = response.run(req)["answer"]
    assert answer["text_en_masked"] == answer["text_en"]


# ---------------------------------------------------------------------- lieux-repères
def landmark(place_id, name, city):
    return {"precise_place": {"id": place_id, "name": name, "label": f"{name} ({city})", "level": "landmark"}}


STAR = landmark("BEN.900.001", "Étoile rouge", "Cotonou")
AKPAKPA = landmark("BEN.900.009", "Akpakpa", "Cotonou")


def trip(path, departure, destination, via=(), meta=None, km=100):
    normalized = {"departure": departure, "destination": destination, "via": list(via)}
    if meta is not None:
        normalized["meta"] = meta
    return response.run({"created_at": "2026-12-11T09:00:00Z", "error": None, "normalized": normalized,
                         "route": {"path": path, "distance_km": km}})["answer"]


def test_landmark_is_cited_tagged_and_restored():
    answer = trip(["Cotonou", "Allada", "Bohicon"], "Cotonou", "Bohicon",
                  meta={"departure": STAR, "destination": {}, "via": []})
    assert answer["text_en"].startswith("Your route: Étoile rouge (Cotonou), Allada, Bohicon.")
    assert answer["text_en_masked"].startswith("Your route: <LOC_BEN.900.001>, <LOC_BEN.003.002>, <LOC_BEN.012.003>.")
    assert response.unmask_places(answer["text_en_masked"]) == answer["text_en"]
    assert answer["meta"]["places"][0] == {"name": "Étoile rouge", "label": "Étoile rouge (Cotonou)",
                                           "id": "BEN.900.001", "level": "landmark", "city": "Cotonou"}


@pytest.mark.parametrize("meta", [None, {}, {"departure": None, "destination": None, "via": None}])
def test_without_landmark_details_the_city_is_cited(meta):
    assert trip(["Cotonou", "Bohicon"], "Cotonou", "Bohicon", meta=meta)["text_en"].startswith(
        "Your route: Cotonou, Bohicon.")


def test_two_landmarks_in_the_same_city_give_no_distance():
    answer = trip(["Cotonou"], "Cotonou", "Cotonou", km=0, meta={"departure": AKPAKPA, "destination": STAR, "via": []})
    assert answer["text_en"] == ("Akpakpa (Cotonou) and Étoile rouge (Cotonou) are in the same city, Cotonou. "
                                 "I can only compute routes between cities.")
    assert answer["text_en_masked"].startswith("<LOC_BEN.900.009> and <LOC_BEN.900.001> are in the same city, "
                                               "<LOC_BEN.008.001>.")
    assert answer["meta"]["same_city"] is True and "arrival_time" not in answer["meta"]


def test_same_city_twice():
    text = trip(["Cotonou"], "Cotonou", "Cotonou", km=0)["text_en"]
    assert text.startswith("Your departure and destination are the same city, Cotonou.")


def test_round_trip_keeps_each_landmark_on_its_own_stop():
    answer = trip(["Cotonou", "Bohicon", "Cotonou"], "Cotonou", "Cotonou", via=["Bohicon"],
                  meta={"departure": AKPAKPA, "destination": STAR, "via": [{}]})
    assert answer["text_en"].startswith("Your route: Akpakpa (Cotonou), Bohicon, Étoile rouge (Cotonou).")
    assert answer["meta"]["same_city"] is False


def test_quartier_is_cited_and_tagged_only_when_it_has_an_id():
    def quartier(place_id, name):
        return {"departure": {"precise_place": {"id": place_id, "name": name, "label": f"{name} (Cotonou)",
                                        "level": "quartier"}}, "destination": {}, "via": []}
    known = trip(["Cotonou", "Bohicon"], "Cotonou", "Bohicon", meta=quartier("BEN.008.001.010.003", "Kouhounou"))
    shared = trip(["Cotonou", "Bohicon"], "Cotonou", "Bohicon", meta=quartier(None, "Cadjehoun"))
    assert known["text_en_masked"].startswith("Your route: <LOC_BEN.008.001.010.003>, <LOC_BEN.012.003>.")
    assert shared["text_en_masked"].startswith("Your route: Cadjehoun (<LOC_BEN.008.001>), <LOC_BEN.012.003>.")
    for answer in (known, shared):
        assert response.unmask_places(answer["text_en_masked"]) == answer["text_en"]
