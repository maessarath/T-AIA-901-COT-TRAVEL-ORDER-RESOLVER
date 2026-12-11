"""Step 12 · Speech synthesis (owner: Bienvenue).

Reads ``answer.text`` and ``answer.lang``; writes the ``speech`` block
(``{"audio_path", "lang", "meta"}``, WAV 16 kHz mono 16-bit in data/out/).
Errors: INTERNAL_ERROR.

The orchestrator only calls ``run``. The implementation lives in ``service.py``.
"""
from __future__ import annotations

from pipeline.speech.service import run

__all__ = ["run"]
