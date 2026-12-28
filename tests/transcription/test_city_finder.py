"""Tests de la recherche des villes par le son. Lancer : pytest tests/transcription/test_city_finder.py"""
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pytest

for folder in (Path(__file__).resolve().parents[2] / "pipeline" / "transcription", Path(__file__).resolve().parents[1]):
    sys.path.insert(0, str(folder))
from city_finder import CityFinder, align, spellings  # noqa: E402

SYMBOLS = ["[PAD]", "[UNK]", "|", "'", ",", ".", "?"] + list("abcdefghijklmnopqrstuvwxyz") + ["ɔ", "ɖ", "ɛ"]
SYMBOLS += [chr(x) for x in (0x300, 0x301, 0x302, 0x304, 0x308, 0x30C, 0x323, 0x327)]
VOCAB = {s: i for i, s in enumerate(SYMBOLS)}
CITIES = [["Cotonou", "Kútɔ́nu"], ["Porto-Novo", "Xɔgbónu"], ["Abomey-Calavi", "Calavi"], ["Abomey"], ["Lokossa"], ["Savè", "Save"], ["Ouidah", "Glexwe", "Glexwé"],
          ["Kandi"], ["Allada"], ["Djougou"], ["Natitingou", "Nati"]]
FINDER = CityFinder(VOCAB, CITIES)  # les seuils du notebook 09


def heard(text):
    """Probabilités d'un modèle qui « entend » exactement ce texte : 90 % sur chaque symbole, un silence entre deux."""
    ids = [VOCAB[c] for c in unicodedata.normalize("NFD", text).replace(" ", "|")]
    rows = np.full((2 * len(ids) + 1, len(VOCAB)), 0.1 / (len(VOCAB) - 1))
    for t, i in enumerate([x for k in ids for x in (0, k)] + [0]):
        rows[t, i] = 0.9
    return np.log(rows)


@pytest.mark.parametrize("text, expected", [
    ("je pars de lo cosa demain", "je pars de Lokossa demain"),
    ("un bus de l'eau cosa ce soir.", "un bus de Lokossa ce soir."),
    ("je veux aller à savait.", "je veux aller à Savè."),
    ("un billet de porto nouveau pour cotonou", "un billet de Porto-Novo pour cotonou"),
    ("je suis à kun dit", "je suis à Kandi"),
    ("un ɖo cotonnou gosín wɛ", "un ɖo Cotonou gosín wɛ"),
    ("mǐ xwe glɛxwe", "mǐ xwe Glexwé"),     # le nom fon garde son accent
])
def test_misspelled_city_is_found(text, expected):
    assert FINDER(heard(text), text)[0] == expected


@pytest.mark.parametrize("text", [
    "il savait que le bus partait",         # même son que Savè, sans mot de trajet
    "quand dit il merci",                   # proche de Kandi
    "mi mɔ ali ɔ a? savait il lire",        # la ponctuation coupe le lien avec « a »
    "je veux aller à savalou",              # vraie ville, absente du référentiel
    "je veux aller à dantokpa",
    "je pars de godomey",
    "je vais à la maison de ma soeur",
    "elle a acheté du coton blanc",
    "un jló ná yi axi mɛ",
    "je vais à lokossa et à cotonou",       # déjà bien écrites
    "",
])
def test_nothing_is_invented(text):
    assert FINDER(heard(text) if text else np.zeros((5, len(VOCAB))), text) == (text, [])


def test_audio_decides_not_the_text():
    """Le texte dit « candi », mais l'audio dit clairement « marché » : on ne remplace pas."""
    assert FINDER(heard("je vais à marché"), "je vais à candi")[1] == []


def test_abomey_and_calavi_stay_one_city():
    text, chosen = FINDER(heard("je vais à abomé calavit"), "je vais à abomé calavit")
    assert text == "je vais à Abomey-Calavi" and len(chosen) == 1


def test_unknown_symbols_and_short_audio_are_safe():
    assert FINDER(heard("je pars à 8"[:-2]), "je pars à 8 heures")[1] == []
    assert FINDER(np.log(np.full((2, len(VOCAB)), 1 / len(VOCAB))), "je pars de lo cosa") == ("je pars de lo cosa", [])


def test_alignment_gives_the_frames_of_each_symbol():
    ids = [VOCAB[c] for c in "abba"]
    assert align(heard("abba"), ids) == [[1, 1], [3, 3], [5, 5], [7, 7]]


def test_spellings_cover_what_the_model_writes():
    assert tuple("lokosa") in spellings("Lokossa") and tuple("leaukosa") in spellings("Lokossa")
    assert tuple("savai") in spellings("Savè")
