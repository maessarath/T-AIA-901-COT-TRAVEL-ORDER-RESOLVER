"""What every engine has in common.

Each engine is a subclass with two things of its own: ``load(settings)`` builds it from the configuration, and
``synthesize(text)`` returns the waveform. The rest of the pipeline only uses the members below.
"""
from __future__ import annotations

import numpy as np

from pipeline.speech.text import PreparedText, prepare_text


class BaseSynthesizer:
    sample_rate: int
    vocab: frozenset[str] | None = None    # symbols the model can read; None: its tokenizer reads any text
    # Numbers and French words inside a fon sentence (text/french.py):
    #   "respell": written with fon letters (model trained on fon letters only)
    #   "keep":    numbers as French words, French words unchanged (model trained with French spelling)
    french: str | None = None

    def prepare(self, text: str, lang: str) -> PreparedText:
        """The answer in the exact form this model reads."""
        return prepare_text(text, lang, self.vocab, french=self.french)

    def voices(self) -> list[str]:
        """Names of the voices this model can take, in the order used by the configuration."""
        return []

    def synthesize(self, text: str) -> np.ndarray:
        """Mono float waveform in [-1, 1] at ``sample_rate``."""
        raise NotImplementedError
