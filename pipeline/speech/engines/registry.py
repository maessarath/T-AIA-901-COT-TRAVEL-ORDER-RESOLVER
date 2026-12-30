"""Model registry: resolves ``answer.lang`` to a synthesizer, loads it once and keeps it in memory.

Loading a model takes seconds to minutes; synthesizing a sentence takes a fraction of that. The registry therefore
loads each language on its first request and reuses it for the next ones.

Each engine is one class in its own file, with the same two members: ``load(settings)`` and ``synthesize(text)``.
The engine of a language is chosen in ``configs/inference.toml``.
"""
from __future__ import annotations

import importlib
import threading
from typing import Callable, Protocol

import numpy as np

from pipeline.speech.config import InferenceConfig, ModelSettings


class SpeechUnavailable(RuntimeError):
    """The speech dependencies (torch, transformers) are not installed in this environment."""


class ModelNotFound(RuntimeError):
    """The configured model folder does not exist (for example, the fine-tuned weights were not downloaded)."""


class LanguageNotConfigured(LookupError):
    """No model is configured for this language."""


class Synthesizer(Protocol):
    """What the service needs. The engines also inherit ``prepare`` and ``voices`` from ``BaseSynthesizer``."""

    sample_rate: int
    vocab: frozenset[str] | None   # symbols the model can read, used by the text front-end; None: any text

    def synthesize(self, text: str) -> np.ndarray:
        """Mono float waveform in [-1, 1] at ``sample_rate``."""
        ...


Loader = Callable[[ModelSettings], Synthesizer]

# engine name in the configuration: module and class. Imported late: torch and the engines are heavy.
ENGINE_CLASSES = {
    "vits": ("pipeline.speech.engines.vits", "VitsSynthesizer"),
    "speecht5": ("pipeline.speech.engines.speecht5", "SpeechT5Synthesizer"),
    "spark": ("pipeline.speech.engines.spark", "SparkSynthesizer"),
    "f5": ("pipeline.speech.engines.f5", "F5Synthesizer"),
    "omnivoice": ("pipeline.speech.engines.omnivoice", "OmniVoiceSynthesizer"),
}


def default_loader(settings: ModelSettings) -> Synthesizer:
    module, name = ENGINE_CLASSES[settings.engine]
    return getattr(importlib.import_module(module), name).load(settings)


class ModelRegistry:
    def __init__(self, config: InferenceConfig, loader: Loader = default_loader):
        self.config = config
        self._loader = loader
        self._cache: dict[str, Synthesizer] = {}
        self._lock = threading.Lock()

    def settings(self, lang: str) -> ModelSettings:
        try:
            return self.config.models[lang]
        except KeyError:
            raise LanguageNotConfigured(
                f"no speech model configured for '{lang}' (configured: {', '.join(self.config.languages)})"
            ) from None

    def get(self, lang: str) -> Synthesizer:
        settings = self.settings(lang)
        with self._lock:
            if lang not in self._cache:
                self._cache[lang] = self._loader(settings)
            return self._cache[lang]
