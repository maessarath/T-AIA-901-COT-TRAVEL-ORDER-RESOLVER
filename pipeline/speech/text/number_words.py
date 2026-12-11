"""Number verbalization.

Answers contain numbers ("Your route: ... (about 415 km)."). Digits are not in the TTS vocabulary: the tokenizer
would silently drop them and the model would say "about kilometres". Every number is therefore rewritten as words
in the target language before synthesis.

Supported: French (``fra``) and English (``eng``), through ``num2words``.
Not supported yet: fon (``fon``). Fon numerals follow their own composition rules and no verified implementation is
available; numbers are left as digits and reported to the caller, so the gap is visible instead of silent.
"""
from __future__ import annotations

import re

# ISO 639-3 (pipeline contract) to num2words language code.
_NUM2WORDS_LANG = {"fra": "fr", "eng": "en"}

# One pattern per language, because separators differ:
# English "1,200.5" (comma groups thousands, dot is decimal), French "1 200,5" (space groups, comma is decimal).
_NUMBER_PATTERNS = {
    "eng": re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"),
    "fra": re.compile(r"\d{1,3}(?:[   ]\d{3})+(?:,\d+)?|\d+(?:,\d+)?"),
}
_DECIMAL_SEPARATOR = {"eng": ".", "fra": ","}
_ANY_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def is_supported(lang: str) -> bool:
    return lang in _NUM2WORDS_LANG


def parse_number(token: str, lang: str) -> int | float:
    """Parses a number written with the conventions of ``lang`` ("1,200.5" in English, "1 200,5" in French)."""
    decimal = _DECIMAL_SEPARATOR[lang]
    grouping = "," if lang == "eng" else "   "
    digits = "".join(c for c in token if c not in grouping or c == decimal)
    if decimal in digits:
        return float(digits.replace(decimal, "."))
    return int(digits)


def number_to_words(value: int | float, lang: str) -> str:
    """Writes one number as words. Raises ``NotImplementedError`` for unsupported languages."""
    if not is_supported(lang):
        raise NotImplementedError(f"number verbalization is not available for {lang!r}")
    from num2words import num2words

    return num2words(value, lang=_NUM2WORDS_LANG[lang])


def verbalize_numbers(text: str, lang: str) -> tuple[str, list[str]]:
    """Rewrites every number of ``text`` as words.

    Returns the new text and the list of numbers that could not be verbalized (left as digits).
    """
    if not is_supported(lang):
        return text, _ANY_NUMBER.findall(text)

    def replace(match: re.Match) -> str:
        return number_to_words(parse_number(match.group(0), lang), lang)

    return _NUMBER_PATTERNS[lang].sub(replace, text), []
