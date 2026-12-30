"""Étape 7 · Normalisation : paires d'exemples, distance d'édition, chaîne de correspondance."""
import csv
import json
from pathlib import Path

import pytest

import pipeline.normalization as normalization
from pipeline.contract import new_request
from pipeline.normalization import build_places, matcher, places
from pipeline.normalization.distance import edit_distance, similarity
from pipeline.normalization.places import Place

PAIRS = Path(__file__).parent / "normalization"
PAIR_IDS = sorted(p.stem[3:] for p in PAIRS.glob("in_*.json"))
# Paires produites avec TOR_DISAMBIGUATION=1 ; les autres, avec le réglage par défaut (désactivé).
DISAMBIGUATION_PAIRS = {"09", "10", "14"}

# Référentiel fictif et réduit, au niveau quartier : homonymes (D1), mot partagé (D2), priorité au niveau
# le plus large (« TADJI » est une commune et un arrondissement).
FAKE_PLACES = [
    Place("X", "departement", "Kpali", "Kpali", "", ""),
    Place("X.1", "commune", "Agbo-Centre", "Kpali", "Agbo-Centre", ""),
    Place("X.2", "commune", "Agbo-Gare", "Kpali", "Agbo-Gare", ""),
    Place("X.3", "commune", "Lokpo-Centre", "Kpali", "Lokpo-Centre", ""),
    Place("X.4", "commune", "Tadji", "Kpali", "Tadji", ""),
    Place("X.1.001", "arrondissement", "SOKO", "Kpali", "Agbo-Centre", ""),
    Place("X.1.001.001", "quartier", "ZONGO", "Kpali", "Agbo-Centre", "SOKO"),
    Place("X.4.001", "arrondissement", "TADJI", "Kpali", "Tadji", ""),
    Place("X.4.001.001", "quartier", "ZONGO", "Kpali", "Tadji", "TADJI"),
]


@pytest.fixture
def fake_referential(monkeypatch):
    index = matcher.build_index(FAKE_PLACES, "quartier")
    monkeypatch.setattr(matcher, "default_index", lambda *args, **kwargs: index)


@pytest.fixture
def strict_commune(monkeypatch):
    """Seuil haut au-dessus du seuil bas : la zone « incertain » (D4) existe."""
    monkeypatch.setitem(matcher.THRESHOLDS, "commune", matcher.Thresholds(high=0.70, low=0.60, margin=0.15))


def request(departure, destination, via=None):
    req = new_request({"type": "text", "source": "arg", "text": "-"})
    req["places"] = {"departure": departure, "destination": destination, "via": via or []}
    return req


# ---------------------------------------------------------------------- paires in / out
@pytest.fixture
def disambiguation(monkeypatch):
    monkeypatch.setattr(normalization, "DISAMBIGUATION_ENABLED", True)


@pytest.mark.parametrize("pair", PAIR_IDS)
def test_example_pairs(pair, monkeypatch):
    monkeypatch.setattr(normalization, "DISAMBIGUATION_ENABLED", pair in DISAMBIGUATION_PAIRS)
    given = json.loads((PAIRS / f"in_{pair}.json").read_text(encoding="utf-8"))
    expected = json.loads((PAIRS / f"out_{pair}.json").read_text(encoding="utf-8"))
    assert normalization.run(given) == expected


def test_at_least_five_pairs_with_an_error():
    assert len(PAIR_IDS) >= 5
    outs = [json.loads((PAIRS / f"out_{p}.json").read_text(encoding="utf-8")) for p in PAIR_IDS]
    assert any(o["status"] == "error" for o in outs)


# ---------------------------------------------------------------------- distance d'édition
@pytest.mark.parametrize("a, b, expected", [
    ("parakou", "parakou", 0),
    ("kitten", "sitting", 3),
    ("", "abc", 3),
    ("parkou", "parakou", 1),    # insertion
    ("barakou", "parakou", 1),   # remplacement
    ("parakuo", "parakou", 1),   # échange de deux voisines
])
def test_edit_distance(a, b, expected):
    assert edit_distance(a, b) == expected == edit_distance(b, a)


def test_levenshtein_counts_a_swap_as_two():
    assert edit_distance("parakuo", "parakou", transpositions=False) == 2


def test_cutoff_stops_early():
    assert edit_distance("parakou", "natitingou", max_dist=2) == 3
    assert edit_distance("a", "abcdef", max_dist=2) == 3


def test_similarity_depends_on_length():
    assert similarity("natitingu", "natitingou") == pytest.approx(0.9)
    assert similarity("sav", "save") == pytest.approx(0.75)


# ---------------------------------------------------------------------- chaîne de correspondance
@pytest.mark.parametrize("raw, name, method, level", [
    ("Cotonou", "Cotonou", "exact", "commune"),
    ("COTONOU", "Cotonou", "exact", "commune"),
    ("kotonou", "Cotonou", "fuzzy", "commune"),
    ("dassa-zoume", "Dassa-Zoumè", "exact", "commune"),
    ("Abomey", "Abomey", "exact", "commune"),          # exact unique : pas de question sur Abomey-Calavi
    ("Calavi", "Abomey-Calavi", "partial", "commune"),
    ("Novo", "Porto-Novo", "partial", "commune"),
    ("Barakou", "Parakou", "fuzzy", "commune"),        # 1re lettre fausse : le filtre de longueur ne l'écarte pas
    ("PortoNovo", "Porto-Novo", "fuzzy", "commune"),
    ("Tovikliin", "Toviklin", "fuzzy", "commune"),     # faute de la source HDX, corrigée dans le référentiel
])
def test_match_resolves(raw, name, method, level):
    m = matcher.match(raw)
    assert (m.name, m.method, m.level) == (name, method, level)


@pytest.mark.parametrize("raw, name, method", [
    ("Zou", "Zou", "exact"),
    ("Oueme", "Ouémé", "exact"),
    ("Coufo", "Couffo", "fuzzy"),
])
def test_departments_are_refused_by_default(raw, name, method):
    refused = matcher.match(raw)
    assert refused.name is None and refused.refused and refused.level == "departement"
    assert not refused.ambiguous and refused.meta()["refused"] is True
    accepted = matcher.match(raw, matcher.default_index("commune", accept_departments=True))
    assert (accepted.name, accepted.method, accepted.level) == (name, method, "departement")


def test_refused_department_is_not_corrected_into_a_commune():
    # « Coufo » : Couffo (département, 0,83) avant Toffo (commune, 0,67). Sans le département dans l'index,
    # la faute serait corrigée en Toffo.
    assert matcher.match("Coufo").name is None


def test_refused_department_is_never_proposed():
    m = matcher.decide("x", [(0.9, "Zou", _form("Zou", "departement")), (0.89, "Zè", _form("Zè", "commune"))],
                       high=0.95, low=0.6, margin=0.0, refused=frozenset({"departement"}))
    assert m.candidates == ["Zè"]


def _form(name, level):
    return matcher.Form(name.lower(), name, name, name, level, places.LEVELS.index(level), False,
                        frozenset([name.lower()]))


@pytest.mark.parametrize("raw", ["Lyon", "", None, "   ", "-"])
def test_match_rejects(raw):
    m = matcher.match(raw)
    assert m.name is None and not m.ambiguous


# ---------------------------------------------------------------------- niveaux du référentiel
def test_level_setting():
    assert places.level_from_env(None) == "commune" and places.level_from_env(" Quartier ") == "quartier"
    with pytest.raises(ValueError):
        places.level_from_env("ville")


def test_each_level_includes_coarser_levels():
    counts = [len(places.load(level)) for level in places.LEVELS]
    assert counts[:2] == [12, 12 + 77] and counts == sorted(counts)


def test_finer_level_recognizes_more_names():
    assert matcher.match("Akpakpa Dodome", matcher.default_index("commune")).name == "Cotonou"
    m = matcher.match("Akpakpa Dodome", matcher.default_index("quartier"))
    assert (m.name, m.level) == ("AKPAKPA DODOME (4EME ARRONDISSEMENT, Cotonou)", "quartier")


def test_coarsest_level_wins_on_same_name():
    m = matcher.match("Lokossa", matcher.default_index("quartier"))  # commune et 7 quartiers
    assert (m.name, m.level, m.method) == ("Lokossa", "commune", "exact")


def test_real_homonyms_at_quartier_level():
    m = matcher.match("Zongo", matcher.default_index("quartier"))
    assert m.name is None and m.ambiguity == matcher.HOMONYM and len(m.candidates) == matcher.MAX_CANDIDATES


def test_fake_level_priority(fake_referential):
    m = matcher.match("Tadji")
    assert (m.name, m.level) == ("Tadji", "commune")


def test_meta_reports_level_and_id():
    meta = matcher.match("Cotonou").meta()
    assert (meta["level"], meta["id"]) == ("commune", "BEN.008.001")


@pytest.mark.parametrize("name, expected, method", [
    ("COBLY", "Cobli", "similarité"),
    ("OUASSA-PEHUNCO", "Péhunco", "mots inclus"),
    ("ZOGBODOMEY", "Zogbodomè", "similarité"),
    ("KETOU", "Kétou", "exacte"),
])
def test_build_joins_communes_without_a_hand_table(name, expected, method):
    commune, how = build_places.join_commune(name, ["Cobli", "Péhunco", "Zogbodomè", "Kétou", "Pobè"])
    assert commune == expected and how.startswith(method)


def test_build_refuses_an_unsafe_join():
    with pytest.raises(ValueError):
        build_places.join_commune("PARAKOU", ["Cobli", "Kétou"])


@pytest.mark.parametrize("raw, expected", [("Nati", "Natitingou"), ("Whydah", "Ouidah"), ("Glexwe", "Ouidah"),
                                           ("glexwé", "Ouidah"), ("Hogbonou", "Porto-Novo"),
                                           ("Adjatché", "Porto-Novo")])
def test_commune_aliases(raw, expected):
    m = matcher.match(raw)
    assert (m.name, m.method, m.score) == (expected, "alias", 1.0)


def test_alias_column_comes_from_the_build_script():
    """Le CSV n'est jamais modifié à la main : une variante absente de build_places.py serait effacée."""
    everywhere = places.load("quartier")
    assert {p.id: p.aliases for p in everywhere if p.aliases} == build_places.ALIASES
    names = {matcher.referential.key(p.name) for p in everywhere}
    for aliases in build_places.ALIASES.values():
        for alias in aliases:  # jamais le nom d'un autre lieu, quel que soit son niveau
            assert matcher.referential.key(alias) not in names, alias


def test_index_is_built_once():
    assert matcher.default_index() is matcher.default_index()


def test_homonym_is_never_guessed(fake_referential):  # D1
    m = matcher.match("zongo")
    assert m.name is None and m.ambiguity == matcher.HOMONYM
    assert m.candidates == ["ZONGO (SOKO, Agbo-Centre)", "ZONGO (TADJI, Tadji)"]


def test_shared_word_is_never_guessed(fake_referential):  # D2
    m = matcher.match("Centre")
    assert m.name is None and m.ambiguity == matcher.PARTIAL
    assert set(m.candidates) == {"Agbo-Centre", "Lokpo-Centre"}


def test_unique_partial_is_accepted(fake_referential):
    assert matcher.match("Lokpo").name == "Lokpo-Centre"


def test_close_typos_are_never_guessed():  # D3
    m = matcher.match("Kémou")
    assert m.name is None and m.ambiguity == matcher.CLOSE_TYPOS
    assert m.candidates == ["Kérou", "Kétou"]


def test_uncertain_candidate_is_never_guessed(strict_commune):  # D4
    m = matcher.match("Widah")
    assert m.name is None and m.ambiguity == matcher.UNCERTAIN and m.candidates == ["Ouidah"]


def test_margin_counts_a_runner_up_below_the_low_threshold():
    # Le 2e candidat (0,55) est sous le seuil bas (0,60) mais à moins de la marge du 1er : on ne corrige pas.
    scored = [(0.65, "A", _form("A", "commune")), (0.55, "B", _form("B", "commune"))]
    m = matcher.decide("x", scored, high=0.60, low=0.60, margin=0.15)
    assert m.name is None and m.ambiguity == matcher.CLOSE_TYPOS and m.candidates == ["A"]


def test_tie_is_never_guessed():
    scored = [(0.9, "A", _form("A", "commune")), (0.9, "B", _form("B", "commune"))]
    assert matcher.decide("x", scored, high=0.7, low=0.6, margin=0.0).name is None


# ---------------------------------------------------------------------- run()
def test_run_writes_official_names_and_meta():
    req = normalization.run(request("kotonou", "Natitingu", ["bohicon"]))
    assert req["status"] == "running" and req["error"] is None
    norm = req["normalized"]
    assert (norm["departure"], norm["destination"], norm["via"]) == ("Cotonou", "Natitingou", ["Bohicon"])
    assert norm["meta"]["destination"]["method"] == "fuzzy"
    assert norm["meta"]["destination"]["level"] == "commune"


def test_run_refuses_departments_unless_accepted(monkeypatch):
    req = normalization.run(request("Cotonou", "Zou"))
    assert req["error"]["code"] == "UNKNOWN_PLACE" and "departement (Zou)" in req["error"]["message"]
    assert req["normalized"]["meta"]["destination"]["refused"] is True
    monkeypatch.setattr(normalization, "ACCEPT_DEPARTMENTS", True)
    req = normalization.run(request("Cotonou", "Zou"))
    assert req["error"] is None and req["normalized"]["destination"] == "Zou"


def test_run_reads_the_level_setting(monkeypatch):
    monkeypatch.setattr(normalization, "PLACE_LEVEL", "quartier")
    req = normalization.run(request("Cotonou", "Akpakpa Dodome"))
    assert req["normalized"]["destination"] == "AKPAKPA DODOME (4EME ARRONDISSEMENT, Cotonou)"
    monkeypatch.setattr(normalization, "PLACE_LEVEL", "commune")
    req = normalization.run(request("Lyon", "Akpakpa Dodome"))
    assert req["normalized"]["destination"] == "Cotonou"
    assert req["error"]["code"] == "UNKNOWN_PLACE" and "level: commune" in req["error"]["message"]


def test_unknown_place_reports_raw_name():
    req = normalization.run(request("Cotonou", "Lyon"))
    assert req["error"]["code"] == "UNKNOWN_PLACE" and req["error"]["step"] == 7
    assert req["error"]["details"] == {"place": "Lyon"}
    assert req["normalized"]["departure"] == "Cotonou" and req["normalized"]["destination"] is None


def test_unknown_wins_over_doubtful():
    req = normalization.run(request("Widah", "Lyon"))
    assert req["error"]["details"]["place"] == "Lyon"


@pytest.mark.parametrize("places", [None, {}, {"departure": None, "destination": None, "via": None}])
def test_missing_places_never_raise(places):
    req = new_request({"type": "text", "text": "-"})
    if places is not None:
        req["places"] = places
    assert normalization.run(req)["error"]["code"] == "UNKNOWN_PLACE"


# ---------------------------------------------------------------------- désambiguïsation (paramètre)
def test_defaults_are_communes_only():
    assert normalization.PLACE_LEVEL == "commune" and normalization.ACCEPT_DEPARTMENTS is False


def test_disambiguation_is_off_by_default():
    assert normalization.flag_from_env(None) is False
    assert normalization.flag_from_env("0") is False
    assert normalization.flag_from_env(" ON ") is True and normalization.flag_from_env("1") is True


@pytest.mark.parametrize("departure, destination, case", [
    ("zongo", "Tadji", "homonym"),         # D1
    ("Tadji", "Centre", "partial"),        # D2
])
def test_fake_referential_doubts(fake_referential, monkeypatch, departure, destination, case):
    monkeypatch.setattr(normalization, "DISAMBIGUATION_ENABLED", False)
    off = normalization.run(request(departure, destination))
    assert off["error"]["code"] == "UNKNOWN_PLACE"
    monkeypatch.setattr(normalization, "DISAMBIGUATION_ENABLED", True)
    on = normalization.run(request(departure, destination))
    assert on["error"]["code"] == "AMBIGUOUS_PLACE"
    (ambiguity,) = on["error"]["details"]["ambiguities"]
    assert len(ambiguity["candidates"]) >= 2
    meta = on["normalized"]["meta"]
    field = "departure" if meta["departure"].get("ambiguity") else "destination"
    assert meta[field]["ambiguity"] == case and on["normalized"][field] is None


@pytest.mark.parametrize("raw, case", [("Kémou", "close_typos"), ("Widah", "uncertain")])  # D3, D4
def test_real_referential_doubts(disambiguation, strict_commune, raw, case):
    req = normalization.run(request("Parakou", raw))
    assert req["status"] == "error" and req["error"]["code"] == "AMBIGUOUS_PLACE"
    assert req["error"]["details"]["place"] == raw
    assert req["normalized"]["departure"] == "Parakou" and req["normalized"]["destination"] is None
    assert req["normalized"]["meta"]["destination"]["ambiguity"] == case


def test_exact_match_never_asks(disambiguation):
    req = normalization.run(request("Abomey", "Calavi"))
    assert req["error"] is None
    assert (req["normalized"]["departure"], req["normalized"]["destination"]) == ("Abomey", "Abomey-Calavi")


def test_unknown_wins_over_ambiguous(disambiguation):
    assert normalization.run(request("Kémou", "Lyon"))["error"]["code"] == "UNKNOWN_PLACE"


def test_every_doubtful_place_is_listed(disambiguation):
    req = normalization.run(request("Kémou", "Copè", ["Coè"]))
    fields = [a["field"] for a in req["error"]["details"]["ambiguities"]]
    assert fields == ["departure", "destination", "via[0]"]


# ---------------------------------------------------------------------- resolve()
def test_resolve_applies_user_choice(disambiguation):
    req = normalization.run(request("Parakou", "Kémou"))
    req = normalization.resolve(req, {"destination": "Kétou"})
    assert req["status"] == "running" and req["error"] is None
    assert req["normalized"]["destination"] == "Kétou"
    assert req["normalized"]["meta"]["destination"]["method"] == "user"


def test_resolve_handles_via(disambiguation):
    req = normalization.run(request("Parakou", "Cotonou", ["Kémou"]))
    req = normalization.resolve(req, {"via[0]": "Kétou"})
    assert req["error"] is None and req["normalized"]["via"] == ["Kétou"]


@pytest.mark.parametrize("choices", [None, {}, {"destination": "Parakou"}, {"departure": "Kétou"}])
def test_resolve_keeps_error_on_invalid_choice(disambiguation, choices):
    req = normalization.run(request("Parakou", "Kémou"))
    req = normalization.resolve(req, choices)
    assert req["error"]["code"] == "AMBIGUOUS_PLACE" and req["normalized"]["destination"] is None


def test_resolve_needs_a_choice_for_each_place(disambiguation):
    req = normalization.run(request("Copè", "Kémou"))
    assert normalization.resolve(req, {"destination": "Kétou"})["error"]["code"] == "AMBIGUOUS_PLACE"
    assert normalization.resolve(req, {"departure": "Comè", "destination": "Kétou"})["error"] is None


def test_resolve_ignores_other_errors():
    req = normalization.run(request("Cotonou", "Lyon"))
    assert normalization.resolve(req, {"destination": "Lyon"})["error"]["code"] == "UNKNOWN_PLACE"


def test_ambiguous_place_message():
    from pipeline import messages
    details = {"place": "Cetou", "ambiguities": [
        {"field": "departure", "raw": "Widah", "candidates": ["Ouidah"]},
        {"field": "destination", "raw": "Cetou", "candidates": ["Kétou", "Cotonou", "Savè"]}]}
    assert messages.error_message("AMBIGUOUS_PLACE", details) == (
        'I am not sure about "Widah". Did you mean Ouidah? '
        'I am not sure about "Cetou". Did you mean Kétou, Cotonou or Savè?')


@pytest.mark.parametrize("damage", ["no_block", "no_meta", "bad_field"])
def test_resolve_never_raises_and_changes_nothing_on_malformed_request(disambiguation, damage):
    req = normalization.run(request("Parakou", "Kémou"))
    if damage == "no_block":
        del req["normalized"]
    elif damage == "no_meta":
        del req["normalized"]["meta"]
    else:
        req["error"]["details"]["ambiguities"][0]["field"] = "via[x]"
    before = json.dumps(req, sort_keys=True)
    after = normalization.resolve(req, {"destination": "Kétou", "via[x]": "Kétou"})
    assert json.dumps(after, sort_keys=True) == before


# ---------------------------------------------------------------------- lieux-repères
def landmark_of(raw, level="commune"):
    m = matcher.match(raw, matcher.default_index(level))
    return m.name, m.method, m.precise_place and m.precise_place.label


@pytest.mark.parametrize("raw", ["Étoile rouge", "etoile rouge", "ÉTOILE-ROUGE", "place de l'Étoile rouge",
                                 "carrefour Étoile rouge", "le rond-point de l’Étoile Rouge"])
def test_landmark_is_reported_to_its_commune(raw):
    assert landmark_of(raw) == ("Cotonou", "landmark", "Étoile rouge (Cotonou)")


@pytest.mark.parametrize("raw, label", [("marché Dantokpa", "Dantokpa (Cotonou)"),
                                        ("Dantokpa market", "Dantokpa (Cotonou)"),
                                        ("Ganvié", "Ganvié (Sô-Ava)"), ("PK 10", "PK10 (Sèmè-Podji)")])
def test_generic_word_around_a_landmark_is_ignored(raw, label):
    assert landmark_of(raw)[2] == label


def test_landmark_wins_over_a_fuzzy_commune():
    """Sans repère, « Cadjehoun » était corrigé en Adjohoun (0,78), une autre commune."""
    assert landmark_of("Cadjehoun") == ("Cotonou", "landmark", "Cadjèhoun (Cotonou)")
    # Plus proche du repère (0,89) que d'Adjohoun (0,67).
    assert landmark_of("Cadjehuon") == ("Cotonou", "fuzzy", "Cadjèhoun (Cotonou)")
    assert landmark_of("Adjohoun") == ("Adjohoun", "exact", None)


def test_misspelled_landmark():
    assert landmark_of("Etoil rouge") == ("Cotonou", "fuzzy", "Étoile rouge (Cotonou)")
    assert landmark_of("Agl")[1:] == ("none", None)  # 0,75 : sous le seuil


def test_misspelled_quartier_is_never_corrected():
    assert matcher.match("Kouhounuo").precise_place is None and matcher.match("Agontinkom").name is None


@pytest.mark.parametrize("raw", ["Étoile", "rouge", "le marché", "carrefour", "la gare", "place", "aéroport",
                                 "Red Star"])
def test_common_noun_or_part_of_a_landmark_is_rejected(raw):
    assert landmark_of(raw) == (None, "none", None)


def test_landmark_follows_the_level_only_when_its_parent_is_known():
    # Exact au référentiel : le quartier lui-même. Avec un mot générique : le repère, rapporté à ce quartier.
    assert landmark_of("Dantokpa", "quartier") == ("DANTOKPA (6EME ARRONDISSEMENT, Cotonou)", "exact", None)
    assert landmark_of("marché Dantokpa", "quartier") == (
        "DANTOKPA (6EME ARRONDISSEMENT, Cotonou)", "landmark", "DANTOKPA (6EME ARRONDISSEMENT, Cotonou)")
    assert landmark_of("PK10", "arrondissement")[2] == "PK10 (EKPE, Sèmè-Podji)"
    assert landmark_of("Étoile rouge", "quartier") == ("Cotonou", "landmark", "Étoile rouge (Cotonou)")
    assert landmark_of("Étoile rouge", "departement")[2] is None


def test_landmark_and_place_at_equal_score_is_a_doubt():
    index = matcher.build_index([Place("X.1.1", "commune", "Zabota", "K", "Zabota", "")], "commune", landmarks=[
        places.PrecisePlace("BEN.900.999", "Zabata", Place("X.1.2", "commune", "Lokpo", "K", "Lokpo", ""))])
    m = matcher.match("Zabita", index)
    assert m.name is None and m.candidates == ["Zabota", "Zabata (Lokpo)"]


def test_landmark_choice_is_resolved_to_its_commune(disambiguation):
    req = normalization.run(request("Saint-Michel", "Bohicon"))
    assert req["error"]["details"]["ambiguities"][0]["candidates"] == ["Saint-Michel (Cotonou)",
                                                                     "Saint-Michel (Adjarra)"]
    req = normalization.resolve(req, {"departure": "Saint-Michel (Adjarra)"})
    meta = req["normalized"]["meta"]["departure"]
    assert req["status"] == "running" and req["normalized"]["departure"] == "Adjarra"
    assert (meta["method"], meta["level"], meta["precise_place"]["id"]) == ("user", "commune", "BEN.900.006")


def test_landmark_file_is_sound():
    landmarks = places.load_landmarks("quartier")
    assert len({x.id for x in landmarks}) == len(landmarks)
    everywhere = places.load("quartier")
    for x in places.load_landmarks("commune"):
        for text in (x.name, *x.aliases):  # jamais le nom exact d'un lieu d'une autre commune
            k = normalization.matcher.referential.key(text)
            assert {p.commune for p in everywhere if p.commune and normalization.matcher.referential.key(p.name) == k
                    } <= {x.parent.commune}, text


def test_landmark_with_unknown_parent_is_a_data_error(tmp_path):
    bad = tmp_path / "landmarks.csv"
    bad.write_text("id,name,aliases,parent_id,source\nBEN.900.001,X,,BEN.099.001,test\n", encoding="utf-8")
    with pytest.raises(ValueError):
        places.load_landmarks("commune", bad)


def test_landmark_coordinates_are_in_benin_or_empty():
    with places.LANDMARKS_FILE.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            assert bool(row["lat"]) == bool(row["lon"]), row["name"]
            if row["lat"]:
                assert 6.2 < float(row["lat"]) < 12.5 and 0.7 < float(row["lon"]) < 3.9, row["name"]
                assert "OSM" in row["source"], row["name"]


# ---------------------------------------------------------------------- quartiers et arrondissements -> commune
def test_quartier_is_reported_to_its_commune():
    """Sans les quartiers, « Kouhounou » était corrigé en Gogounou (0,67), une autre commune."""
    m = matcher.match("quartier Kouhounou")
    assert (m.name, m.method, m.level) == ("Cotonou", "quartier", "commune")
    assert matcher.precise_place_meta(m.precise_place) == {"id": "BEN.008.001.010.003", "name": "Kouhounou",
                                           "label": "Kouhounou (Cotonou)", "level": "quartier"}


def test_word_shared_by_quartiers_of_one_commune():
    """« Cadjehoun » seul n'est pas dans le référentiel, mais 6 quartiers de Cotonou commencent ainsi."""
    index = matcher.build_index(places.load(), "commune", frozenset({"departement"}), finer=places.load_finer())
    m = matcher.match("Cadjehoun", index)
    assert (m.name, m.precise_place.label, m.precise_place.id) == ("Cotonou", "Cadjehoun (Cotonou)", None)


def test_quartier_name_in_several_communes_is_a_doubt():
    m = matcher.match("Gbégamey")  # quartier d'Allada et de Bantè, début de 5 quartiers de Cotonou
    assert m.name is None and m.ambiguity == "homonym"
    assert set(m.candidates) == {"Gbegamey (Allada)", "Gbegamey (Bantè)", "Gbegamey (Cotonou)"}


@pytest.mark.parametrize("raw", ["marché", "gare", "centre", "ouest", "la", "ste"])
def test_ordinary_word_in_quartier_names_is_rejected(raw):
    m = matcher.match(raw)
    assert m.name is None and not m.ambiguous


@pytest.mark.parametrize("raw, name", [("Lokossa", "Lokossa"), ("Calavi", "Abomey-Calavi"), ("Parakuo", "Parakou")])
def test_commune_still_wins_over_quartiers(raw, name):
    assert matcher.match(raw).name == name and matcher.match(raw).precise_place is None


@pytest.mark.parametrize("choice, commune, place_id", [("Gbegamey (Cotonou)", "Cotonou", None),
                                                       ("Gbegamey (Allada)", "Allada", "BEN.003.002.")])
def test_quartier_choice_is_resolved_to_its_commune(disambiguation, choice, commune, place_id):
    req = normalization.resolve(normalization.run(request("Gbégamey", "Bohicon")), {"departure": choice})
    precise = req["normalized"]["meta"]["departure"]["precise_place"]
    assert req["error"] is None and req["normalized"]["departure"] == commune and precise["label"] == choice
    assert precise["id"] is None if place_id is None else precise["id"].startswith(place_id)


def test_existing_quartier_is_respected_even_close_to_a_commune():
    """« Kéou » est un quartier de Za-Kpota : on ne suppose pas une faute sur Kérou ou Kétou."""
    m = matcher.match("Kéou")
    assert (m.name, m.method, m.precise_place.label) == ("Za-Kpota", "quartier", "Keou (Za-Kpota)")


def test_exact_names_come_before_similarity_and_communes_before_quartiers():
    assert matcher.match("Lokossa").method == "exact"       # commune, aussi le nom de 7 quartiers
    assert matcher.match("Ouando").method == "landmark"     # sinon corrigé en Ouaké ou Kouandé
    assert matcher.match("Kouhounou").method == "quartier"  # sinon corrigé en Gogounou
    assert matcher.match("Parakuo").method == "fuzzy"       # commune mal écrite
