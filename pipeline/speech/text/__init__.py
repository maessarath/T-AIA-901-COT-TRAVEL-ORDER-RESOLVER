"""Text front-end: turns ``answer.text`` into the exact symbol sequence the TTS model can read."""
from __future__ import annotations

from pipeline.speech.text.normalize import PreparedText, prepare_text
from pipeline.speech.text.number_words import number_to_words, verbalize_numbers

__all__ = ["PreparedText", "prepare_text", "number_to_words", "verbalize_numbers"]
