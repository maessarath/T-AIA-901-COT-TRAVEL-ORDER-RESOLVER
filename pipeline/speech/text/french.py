"""French words and numbers inside a fon sentence.

Answers in fon contain numbers ("415 km") and French words or names. Two families of models, two treatments:

- models trained on fon letters only (VITS, SpeechT5) read what they see letter by letter, the fon way. A French
  word is therefore respelled with fon letters from its pronunciation: "bureau" becomes "biro", "Vincent" becomes
  "vɛnsan". Mode ``respell``.
- models trained with the original French spelling of loanwords (Spark-TTS, F5-TTS, OmniVoice) keep the words as
  written. Mode ``keep``.

In both modes numbers are first written as French words (1990: "mille neuf cent quatre-vingt-dix"), the way
numbers are commonly said in everyday fon speech, then treated like any French word.

Steps of ``respell``:
1. spot French words: typical spelling (eau, ou, ch, final consonant) or French dictionary word, with no fon mark;
   a word can be forced by writing it in brackets: [Vincent];
2. get the pronunciation with gruut (French lexicon, and rules for unknown words);
3. write each sound with the closest fon letter (table ``_SOUNDS``).
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

# French sound (phonetic alphabet) to fon spelling. Sounds missing in fon take the nearest one: the "u" of "rue"
# becomes i, "eu" becomes e, nasal vowels are written vowel + n as in fon.
_SOUNDS = {"a": "a", "ɑ": "a", "e": "e", "ɛ": "ɛ", "i": "i", "o": "o", "ɔ": "ɔ", "u": "u", "y": "i", "ø": "e",
           "œ": "ɛ", "ə": "e", "ɑ̃": "an", "ɛ̃": "ɛn", "ɔ̃": "ɔn", "œ̃": "ɛn",
           "p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "g": "g", "ɡ": "g", "f": "f", "v": "v", "s": "s",
           "z": "z", "m": "m", "n": "n", "l": "l", "ʁ": "r", "r": "r", "ʃ": "c", "ʒ": "j", "ɲ": "ny", "ŋ": "n",
           "j": "y", "w": "w", "ɥ": "w"}

_FRENCH_ONLY = set("çœqëï")                           # never in a fon word
_FRENCH_ACCENTS = set("éèêàâùûîôëï")                  # also exist in fon (tones): they prove nothing
# A fon word ends with a vowel or n and has no "ou", "eau" or "ch": these shapes mean French.
_FRENCH_SPELLING = re.compile(r"[^aeiounɛɔ]$|eau|ou|au|ai|ei|oi|eu|ea|ph|qu|th|ch|tion")
_DOUBLE_CONSONANT = re.compile(r"(?<=.)([bcdfglmnprst])\1")
_DOUBLE_VOWEL = re.compile(r"([aeiou])\1")
_FON_CLUSTERS = ("gb", "kp", "hw", "xw", "ny")
# One piece of text to examine: [forced word], "quoted words", number, or plain word.
_PIECE = re.compile(r"""\[[^\]]+\]|["“”«»][^"“”«»]{1,60}["“”«»]|\d+(?:[.,]\d+)?|[^\W\d_]+(?:['’-][^\W\d_]+)*""",
                    re.UNICODE)
# Letter names, to spell an acronym (MTN: ɛm te ɛn), with fon letters.
_LETTER_NAMES = {"a": "a", "b": "be", "c": "se", "d": "de", "e": "e", "f": "ɛf", "g": "je", "h": "ac", "i": "i",
                 "j": "ji", "k": "ka", "l": "ɛl", "m": "ɛm", "n": "ɛn", "o": "o", "p": "pe", "q": "ki", "r": "ɛr",
                 "s": "ɛs", "t": "te", "u": "i", "v": "ve", "w": "dubleve", "x": "iks", "y": "igrɛk", "z": "zɛd"}


def _without_tones(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word) if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def _french_lexicon() -> frozenset[str]:
    """The 90 000 words of the French lexicon shipped with gruut, with and without accents."""
    import sqlite3

    import gruut_lang_fr

    database = sqlite3.connect(Path(gruut_lang_fr.__file__).parent / "lexicon.db")
    words = {w.lower() for (w,) in database.execute("select distinct word from word_phonemes")}
    return frozenset(words | {_without_tones(w) for w in words})


def is_french(word: str, quoted: bool = False) -> bool:
    """``quoted``: the word was between quotation marks, which in the corpus flags a foreign word or a name; short
    dictionary words (un, de, robe) are then accepted too.

    Accents cannot decide: "é" is an accented e in French and an e with a high tone in fon. The checks are, in
    order: letters specific to each language, spelling, then the French dictionary."""
    word = unicodedata.normalize("NFC", word).lower().replace("ε", "ɛ")
    bare = _without_tones(word)
    if len(bare) < (2 if quoted else 3):
        return False
    if set(word) & _FRENCH_ONLY:
        return True
    if (set(bare) & set("ɛɔɖ") or any(c in bare for c in _FON_CLUSTERS)
            or set(word) - _FRENCH_ACCENTS - set(bare) or _DOUBLE_VOWEL.search(bare)):
        return False       # fon letter, cluster or long vowel, or a tone French does not write (ǎ, ì, ó...)
    if _FRENCH_SPELLING.search(bare):
        return True        # also covers names: Vincent, Cotonou, Romuald
    known = word in _french_lexicon() or bare in _french_lexicon()
    # Without a spelling clue a short word may belong to both languages (ton, son, vin): left to fon.
    return known and (quoted or len(bare) >= 5 or bool(_DOUBLE_CONSONANT.search(bare)))


@lru_cache(maxsize=4096)
def to_fon_spelling(words: str) -> str:
    """A French word (or group of words) written the fon way, from its pronunciation."""
    import gruut

    sounds = [p for sentence in gruut.sentences(words, lang="fr") for w in sentence if w.phonemes for p in w.phonemes]
    written = "".join(_SOUNDS.get(p, _SOUNDS.get(_without_tones(p), "")) for p in sounds)
    return written or words.lower()


def number_in_french(token: str) -> str:
    from num2words import num2words

    if re.fullmatch(r"\d+[.,]\d+", token):
        whole, decimals = re.split(r"[.,]", token)
        return num2words(int(whole), lang="fr") + " virgule " + num2words(int(decimals), lang="fr")
    return num2words(int(token), lang="fr")


def _read_quoted(word: str) -> str:
    """A word found between quotation marks: acronym spelled out, French word respelled, anything else kept."""
    if word.isupper() and 2 <= len(word) <= 5 and not re.search(r"[AEIOUY]", word):
        return " ".join(_LETTER_NAMES.get(c, c) for c in word.lower())
    return to_fon_spelling(word) if is_french(word, quoted=True) else word


def adapt_french(text: str, respell: bool) -> tuple[str, list[tuple[str, str]]]:
    """Returns the rewritten text and the list of (original, rewritten) pieces; the rest of the text is untouched.

    ``respell`` False: numbers become French words, French words stay as written.
    ``respell`` True: numbers and French words are written with fon letters."""
    rewritten: list[tuple[str, str]] = []

    def replace(match: re.Match) -> str:
        piece = match.group(0)
        if not respell:
            if not piece[0].isdigit():
                if piece[0] == "[":
                    return piece[1:-1]
                return re.sub(r"\d+(?:[.,]\d+)?", lambda m: number_in_french(m.group(0)), piece)
            rewritten.append((piece, number_in_french(piece)))
            return rewritten[-1][1]
        if piece[0] == "[":
            source = piece[1:-1]
        elif piece[0] in '"“”«»':         # each quoted word is examined with the loose rule; the marks are dropped
            inner = piece[1:-1].strip()
            written = re.sub(r"[^\W\d_]+", lambda m: _read_quoted(m.group(0)), inner)
            if written != inner:
                rewritten.append((piece, written))
            return written
        elif piece[0].isdigit():
            source = number_in_french(piece)
        elif is_french(piece):
            source = piece
        else:
            return piece
        written = " ".join(to_fon_spelling(part) for part in re.split(r"[\s-]+", source) if part)
        rewritten.append((piece, written))
        return written

    return _PIECE.sub(replace, text), rewritten
