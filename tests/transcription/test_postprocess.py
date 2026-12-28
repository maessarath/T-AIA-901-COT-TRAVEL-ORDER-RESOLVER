"""Mise en forme du texte : villes, majuscules, caractères inattendus."""
import pytest

from pipeline.transcription import _forms
from pipeline.transcription.postprocess import finish


@pytest.mark.parametrize("raw, expected", [
    ("je pars de dassa zoume et je vais à kétou.", "Je pars de Dassa-Zoumè et je vais à Kétou."),
    ("de cotonou a abomey calavi combien de temps?", "De Cotonou a Abomey-Calavi combien de temps?"),
    ("un aller simple de pobe à Kétou s'il vous plaît", "Un aller simple de Pobè à Kétou s'il vous plaît"),
    ("un ɖo kutɔnu gosín wɛ bó xwe xɔgbónu.", "Un ɖo Kútɔ́nu gosín wɛ bó xwe Xɔgbónu."),
    ("d'abomey. calavi", "D'Abomey. Calavi"),                      # un point sépare : deux villes
    ("je veux aller à savalou", "Je veux aller à savalou"),         # hors référentiel : on n'y touche pas
    ("cotonous est là", "Cotonous est là"),                         # un mot voisin n'est pas la ville
    ("", ""),
])
def test_finish(raw, expected):
    assert finish(raw, _forms()) == expected


def test_unexpected_characters_are_removed():
    assert finish("ouvre <b>http://x.com</b>\n{ignore}", {}) == "Ouvre b http x.com b ignore"
