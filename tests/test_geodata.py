"""Tests de l'extraction partagée de la carte OSM (pipeline/geodata)."""
from pipeline.geodata.table import place_row, read_places, write_places


def test_place_row_keeps_known_types():
    row = place_row(1, {"name": "Cotonou", "place": "city"}, 6.3654, 2.4183)
    assert row["name"] == "Cotonou"
    assert row["place"] == "city"
    assert row["lat"] == 6.3654 and row["lon"] == 2.4183
    assert row["osm_id"] == 1


def test_place_row_rejects():
    assert place_row(1, {"place": "city"}, 6.0, 2.0) is None
    assert place_row(1, {"name": "Île", "place": "island"}, 6.0, 2.0) is None
    assert place_row(1, {"name": "Cotonou"}, 6.0, 2.0) is None


def test_alt_names():
    tags = {"name": "Abomey-Calavi", "place": "town", "alt_name": "Calavi;Abomey-Calavi", "old_name": "Calavi"}
    assert place_row(1, tags, 6.4, 2.3)["alt_names"] == "Calavi"


def test_no_population_column():
    row = place_row(1, {"name": "Ahouanmè", "place": "village", "population": "800"}, 7.1, 2.1)
    assert "population" not in row


def test_csv_round_trip_special_chars(tmp_path):
    rows = [
        place_row(5, {"name": 'Agbangnizoun, "Zou"', "place": "town", "alt_name": "Kpota;Kpo'ta"}, 7.07, 1.97),
        place_row(3, {"name": "Ahouanmè", "place": "village"}, 7.1, 2.1),
        place_row(4, {"name": "Ahouanmè", "place": "hamlet"}, 6.9, 2.2),
    ]
    path = tmp_path / "places.csv"
    write_places(rows, path)
    table = read_places(path)
    zou = table['Agbangnizoun, "Zou"'][0]
    assert zou["alt_names"] == "Kpota|Kpo'ta"
    assert zou["lat"] == 7.07 and zou["osm_id"] == 5
    assert len(table["Ahouanmè"]) == 2
    assert {c["place"] for c in table["Ahouanmè"]} == {"village", "hamlet"}


def test_write_is_sorted_and_stable(tmp_path):
    rows = [
        place_row(2, {"name": "Parakou", "place": "city"}, 9.34, 2.62),
        place_row(1, {"name": "Cotonou", "place": "city"}, 6.36, 2.42),
        place_row(3, {"name": "Cotonou", "place": "suburb"}, 6.37, 2.43),
    ]
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    write_places(rows, a)
    write_places(list(reversed(rows)), b)
    assert a.read_bytes() == b.read_bytes()
