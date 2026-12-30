"""Unit tests of the speech text front-end (pipeline/speech/text)."""
from __future__ import annotations

import unicodedata

import pytest

from pipeline.speech.text import number_to_words, prepare_text, verbalize_numbers

# Vocabulary of facebook/mms-tts-fon (46 symbols), copied so that the tests need no model download.
FON_VOCAB = set(
    " '-_abcdefghijklmnopstuvwxyz"
    "áèéìíóúđěǎǐǒǔɔɖɛ́̌"
)


def test_fon_vocab_size():
    assert len(FON_VOCAB) == 46


@pytest.mark.parametrize(
    ("value", "lang", "expected"),
    [
        (177, "fra", "cent soixante-dix-sept"),
        (71, "fra", "soixante et onze"),
        (415, "eng", "four hundred and fifteen"),
        (2.5, "fra", "deux virgule cinq"),
    ],
)
def test_number_to_words(value, lang, expected):
    pytest.importorskip("num2words")
    assert number_to_words(value, lang) == expected


def test_number_to_words_fon_is_not_guessed():
    with pytest.raises(NotImplementedError):
        number_to_words(3, "fon")


def test_separators_follow_the_language():
    pytest.importorskip("num2words")
    assert verbalize_numbers("1,200 km", "eng")[0] == "one thousand, two hundred km"
    assert verbalize_numbers("2,5 km", "fra")[0] == "deux virgule cinq km"
    assert verbalize_numbers("1 200 km", "fra")[0] == "mille deux cents km"


def test_route_answer_english():
    pytest.importorskip("num2words")
    prepared = prepare_text("Your route: Porto-Novo, Cotonou, Abomey (about 177 km).", "eng")
    assert prepared.text == ("your route: porto-novo, cotonou, abomey "
                             "(about one hundred and seventy-seven kilometres).")
    assert prepared.unverbalized_numbers == ()


def test_unit_singular_and_plural_in_french():
    pytest.importorskip("num2words")
    assert prepare_text("1 km", "fra").text == "un kilomètre"
    assert prepare_text("415 km", "fra").text == "quatre cent quinze kilomètres"


def test_fon_numbers_are_reported_not_silently_dropped():
    prepared = prepare_text("kilomɛtlu 415", "fon", FON_VOCAB)
    assert prepared.unverbalized_numbers == ("415",)
    assert set("415") <= set(prepared.dropped_chars)


def test_fon_lookalikes_and_apostrophes():
    assert prepare_text("Ɛε ’", "fon").text == "ɛɛ '"


def test_out_of_vocab_letter_keeps_its_vowel():
    # "à" is not in the fon vocabulary: the tokenizer would drop the whole letter. We keep the vowel.
    prepared = prepare_text("à", "fon", FON_VOCAB)
    assert prepared.text == "a"
    assert prepared.dropped_chars == ("̀",)


def test_tones_of_the_vocabulary_are_kept():
    text = "a ka mɔ nǔ e un sɛ́dó we ɖo whatsap jí sɔ é a ?"
    prepared = prepare_text(text, "fon", FON_VOCAB)
    assert set(prepared.text) <= FON_VOCAB
    assert prepared.text == unicodedata.normalize("NFD", "a ka mɔ nǔ e un sɛ́dó we ɖo whatsap jí sɔ é a").replace(
        unicodedata.normalize("NFD", "ǔ"), "ǔ").replace(unicodedata.normalize("NFD", "é"), "é").replace(
        unicodedata.normalize("NFD", "ó"), "ó").replace(unicodedata.normalize("NFD", "í"), "í")


def test_punctuation_outside_vocab_does_not_glue_words():
    assert prepare_text("cotonou,bohicon", "fon", FON_VOCAB).text == "cotonou bohicon"


def test_letters_missing_from_fon_vocab_are_substituted():
    assert prepare_text("Parakou, Porto-Novo", "fon", FON_VOCAB).text == "palakou polto-novo"
    assert prepare_text("Parakou", "fon", FON_VOCAB).dropped_chars == ()


def test_substitution_is_only_for_fon():
    assert prepare_text("Parakou", "fra", set("pakou")).text == "paakou"


def test_padding_symbol_is_never_sent():
    assert "_" not in prepare_text("a_b", "fon", FON_VOCAB).text


def test_empty_text():
    assert prepare_text("   ", "fra").text == ""


# ------------------------------------------------------------------ numbers and French words in fon

def test_fon_numbers_are_said_in_french_when_the_engine_asks_for_it():
    pytest.importorskip("num2words")
    prepared = prepare_text("Ali towe : Cotonou, Parakou (415 km).", "fon", None, french="keep")
    assert prepared.text == "ali towe : cotonou, parakou (quatre cent quinze kilomètres)."
    assert prepared.unverbalized_numbers == () and ("415", "quatre cent quinze") in prepared.rewritten


def test_french_words_are_respelled_with_fon_letters():
    pytest.importorskip("gruut")
    pytest.importorskip("gruut_lang_fr")
    prepared = prepare_text("Jean Vincent wá Cotonou ɖò 1990.", "fon", None, french="respell")
    assert prepared.text == "jan vɛnsan wá kɔtɔnu ɖò mil nɛf san katr vɛn dis."
    assert prepared.unverbalized_numbers == ()


def test_fon_words_are_never_taken_for_french():
    pytest.importorskip("gruut_lang_fr")
    from pipeline.speech.text.french import is_french

    assert not any(is_french(word) for word in ["nǔ", "ɖokpó", "gbɛ", "mǐtɔn", "wá", "kpɔ́n"])
    assert all(is_french(word) for word in ["Vincent", "Cotonou", "bureau", "kilomètres"])


def test_without_a_french_mode_fon_numbers_are_still_reported():
    prepared = prepare_text("Cotonou Parakou 415 km", "fon")
    assert prepared.unverbalized_numbers == ("415",) and prepared.rewritten == ()
