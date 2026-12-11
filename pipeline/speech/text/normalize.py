"""Text normalization: turns ``answer.text`` into the exact character sequence the TTS model can read.

Why this module exists: the MMS/VITS tokenizer silently drops every character outside its vocabulary. A single
precomposed letter that the vocabulary lacks (for instance "à" in the fon model) disappears entirely, vowel
included, and the audio no longer matches the text. Each step below prevents one such silent loss:

1. Unicode NFC, then look-alike characters mapped to the fon alphabet (Greek epsilon to open e, curly apostrophes).
2. Units written as words ("km"), with singular or plural depending on the number.
3. Numbers written as words (see ``number_words``).
4. Lowercase; the padding symbol "_" of the tokenizer is never sent as text.
5. If the model vocabulary is given: Latin letters the fon model lacks are replaced by the closest fon sound
   (r by l, q by k), so that city names such as "Parakou" or "Porto-Novo" keep all their syllables. In Gbe languages
   [r] is a variant of /l/, which makes l the natural substitute. Other characters outside the vocabulary are
   decomposed (NFD) and only the parts the model knows are kept, so "à" becomes "a" instead of nothing. Punctuation and symbols outside the vocabulary become a space,
   so that words are not glued together.
6. Spaces collapsed.

Everything that could not be kept is reported in ``PreparedText``, so the caller can log it in ``speech.meta``.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass

from pipeline.speech.text.number_words import verbalize_numbers

# Apostrophes, for every language.
_APOSTROPHES = {"’": "'", "‘": "'", "ʼ": "'", "`": "'"}
# Characters often typed instead of the fon letters ɛ, ɔ, ɖ.
_FON_LOOKALIKES = {"ε": "ɛ", "Ɛ": "ɛ", "Ɔ": "ɔ", "Ɖ": "ɖ"}

# Units: (singular, plural) per language. Fon is left as written until verified words are available.
# Letters missing from the fon vocabulary, replaced by the nearest fon sound instead of being dropped.
_FON_LETTER_SUBSTITUTES = {"r": "l", "q": "k"}

_UNITS = {
    "fra": {"km": ("kilomètre", "kilomètres")},
    "eng": {"km": ("kilometre", "kilometres")},
}
_NUMBER_BEFORE_UNIT = r"(?P<number>\d+(?:[.,]\d+)?)\s*"

_SPACES = re.compile(r"\s+")


@dataclass(frozen=True)
class PreparedText:
    """Result of the normalization."""

    text: str
    unverbalized_numbers: tuple[str, ...] = ()
    dropped_chars: tuple[str, ...] = ()


def replace_lookalikes(text: str, lang: str) -> str:
    table = dict(_APOSTROPHES)
    if lang == "fon":
        table.update(_FON_LOOKALIKES)
    for source, target in table.items():
        text = text.replace(source, target)
    return text


def expand_units(text: str, lang: str) -> str:
    """Writes units as words: "1 km" becomes "1 kilomètre", "415 km" becomes "415 kilomètres"."""
    for unit, (singular, plural) in _UNITS.get(lang, {}).items():

        def with_number(match: re.Match) -> str:
            number = match.group("number")
            return f"{number} {singular if number == '1' else plural}"

        text = re.sub(_NUMBER_BEFORE_UNIT + rf"{unit}\b", with_number, text)
        text = re.sub(rf"\b{unit}\b", plural, text)
    return text


def restrict_to_vocab(text: str, vocab: Collection[str], substitutes: dict[str, str] | None = None
                      ) -> tuple[str, list[str]]:
    """Keeps only what the model can read; returns the text and the characters that were lost."""
    substitutes = substitutes or {}
    kept, dropped = [], []
    for char in text:
        substitute = substitutes.get(char)
        if char not in vocab and substitute is not None and substitute in vocab:
            kept.append(substitute)
            continue
        if char in vocab:
            kept.append(char)
            continue
        if unicodedata.category(char)[0] in "PSZ":
            kept.append(" ")
            continue
        parts = unicodedata.normalize("NFD", char)
        known = [p for p in parts if p in vocab]
        kept.extend(known)
        dropped.extend(p for p in parts if p not in vocab)
    return "".join(kept), dropped


def prepare_text(text: str, lang: str, vocab: Collection[str] | None = None) -> PreparedText:
    """Normalizes ``text`` for a TTS model of language ``lang`` (ISO 639-3) with the given vocabulary."""
    text = unicodedata.normalize("NFC", str(text))
    text = replace_lookalikes(text, lang)
    text = expand_units(text, lang)
    text, unverbalized = verbalize_numbers(text, lang)
    text = text.lower().replace("_", " ")
    dropped: list[str] = []
    if vocab is not None:
        text, dropped = restrict_to_vocab(text, vocab, _FON_LETTER_SUBSTITUTES if lang == "fon" else None)
    text = _SPACES.sub(" ", text).strip()
    return PreparedText(text=text, unverbalized_numbers=tuple(unverbalized), dropped_chars=tuple(dropped))
