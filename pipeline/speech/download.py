"""Downloads and loads the model of every configured language once, so that later runs need no network.

    python -m pipeline.speech.download            # every language
    python -m pipeline.speech.download fon        # one language

Run it before a demonstration: the first synthesis of a model otherwise waits for its download.
"""
from __future__ import annotations

import sys
import time

from pipeline.speech.config import load_inference_config
from pipeline.speech.engines import ModelRegistry


def main(languages: list[str]) -> int:
    registry = ModelRegistry(load_inference_config())
    failures = 0
    for lang in languages or list(registry.config.languages):
        settings = registry.settings(lang)
        start = time.perf_counter()
        try:
            registry.get(lang)
        except Exception as exc:  # report every language, do not stop at the first failure
            failures += 1
            print(f"{lang}: {settings.engine} FAILED ({type(exc).__name__}: {exc})")
        else:
            print(f"{lang}: {settings.engine} ready ({settings.location}) in {time.perf_counter() - start:.0f} s")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
