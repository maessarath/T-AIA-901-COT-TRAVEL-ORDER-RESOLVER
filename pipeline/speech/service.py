"""Pipeline contract for step 12: read the answer, synthesize it, write the ``speech`` block.

- Reads ``answer.text`` and ``answer.lang``; writes only ``speech``.
- Success: ``speech = {"audio_path", "lang", "duration_s", "sample_rate", "meta"}``, WAV in ``data/out/<id>.wav``.
- Failure: never raises. ``speech.audio_path`` is None, ``speech.error`` says why, and the request is marked
  ``INTERNAL_ERROR`` at step 12, unless an earlier step already failed: that first error is the one the user must
  hear about, so it is kept.
- Speech dependencies not installed (torch, transformers): ``speech.skipped`` is True with the reason. The text
  answer is still displayed; the request is not marked as failed.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

from pipeline.contract import OUT_DIR, ErrorCode, Step, fail, failed
from pipeline.speech.audio import write_wav
from pipeline.speech.config import SPEECH_DIR, ModelSettings, load_inference_config
from pipeline.speech.engines import ModelRegistry, SpeechUnavailable
from pipeline.speech.text import prepare_text

log = logging.getLogger(__name__)

_registry: ModelRegistry | None = None


class NothingToSay(ValueError):
    """The answer has no text the model can pronounce."""


def get_registry() -> ModelRegistry:
    """Registry built from ``configs/inference.toml`` on first use, shared by every request of the process."""
    global _registry
    if _registry is None:
        _registry = ModelRegistry(load_inference_config())
    return _registry


def run(req: dict, registry: ModelRegistry | None = None) -> dict:
    answer = req.get("answer") or {}
    lang, text = answer.get("lang"), answer.get("text") or ""
    try:
        registry = registry or get_registry()
        if not text.strip():
            raise NothingToSay("the answer has no text")
        settings = registry.settings(lang)
        synthesizer = registry.get(lang)
        # Each engine prepares the text its own way (numbers and French words in fon depend on its training).
        prepare = getattr(synthesizer, "prepare", None)
        prepared = prepare(text, lang) if prepare else prepare_text(text, lang, synthesizer.vocab)
        if not prepared.text.strip():
            raise NothingToSay(f"no character of the answer is known to the {lang} model")
        start = time.perf_counter()
        waveform = synthesizer.synthesize(prepared.text)
        elapsed = time.perf_counter() - start  # synthesis only: model loading happens once, on first use
        audio = write_wav(OUT_DIR / f"{req['id']}.wav", waveform, synthesizer.sample_rate)
    except SpeechUnavailable as exc:
        log.warning("speech synthesis skipped: %s", exc)
        req["speech"] = {"audio_path": None, "lang": lang, "skipped": True, "reason": str(exc)}
        return req
    except Exception as exc:  # contract: a module reports its errors, it never raises
        message = f"{type(exc).__name__}: {exc}"
        log.error("speech synthesis failed: %s", message)
        req["speech"] = {"audio_path": None, "lang": lang, "error": message}
        if not failed(req):
            fail(req, ErrorCode.INTERNAL_ERROR, Step.SPEECH, f"Speech synthesis failed. {message}")
        return req

    req["speech"] = {
        **audio,
        "lang": lang,
        "meta": {
            "model": _model_name(settings),
            "spoken_text": prepared.text,
            "unverbalized_numbers": list(prepared.unverbalized_numbers),
            "dropped_chars": list(prepared.dropped_chars),
            "rewritten_words": [list(pair) for pair in prepared.rewritten],
            "synthesis_s": round(elapsed, 3),
            "real_time_factor": round(elapsed / audio["duration_s"], 3) if audio["duration_s"] else None,
        },
    }
    return req


def _model_name(settings: ModelSettings) -> str:
    """Hub id, or local folder relative to this module (no machine-specific absolute path in the output)."""
    if not settings.is_local:
        return settings.location
    path = Path(settings.location)
    try:
        return path.relative_to(SPEECH_DIR).as_posix()
    except ValueError:
        return path.name
