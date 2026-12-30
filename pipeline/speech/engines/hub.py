"""Where the weights come from: a local folder of this module, or a Hugging Face repository.

Weights are never stored in git. A model given by ``hub_id`` is downloaded on its first use and then read from the
Hugging Face cache, so later runs need no network. ``revision`` in the configuration pins the exact version.
"""
from __future__ import annotations

import importlib
from pathlib import Path

from pipeline.speech.config import SPEECH_DIR, ModelSettings
from pipeline.speech.engines.registry import ModelNotFound, SpeechUnavailable


def require(*modules: str):
    """Imports the heavy dependencies of an engine; a missing one means speech is skipped, not failed."""
    loaded = []
    for name in modules:
        try:
            loaded.append(importlib.import_module(name))
        except ImportError as exc:
            raise SpeechUnavailable(
                f"{exc.name} is not installed (see pipeline/speech/requirements.txt)"
            ) from exc
    return loaded[0] if len(loaded) == 1 else loaded


def download(repo_id: str, revision: str | None = None, patterns: list[str] | None = None) -> Path:
    hub = require("huggingface_hub")
    return Path(hub.snapshot_download(repo_id, revision=revision, allow_patterns=patterns))


def model_dir(settings: ModelSettings, required_file: str) -> Path:
    """Folder holding the weights of ``settings``, downloaded if it is a Hugging Face id."""
    if settings.is_local:
        folder = Path(settings.location)
    else:
        folder = download(settings.location, settings.option("revision"))
    if not (folder / required_file).is_file():
        raise ModelNotFound(f"no {settings.engine} model in {settings.location} ({required_file} is missing)")
    return folder


def resource(value: str, patterns: list[str] | None = None) -> Path:
    """A companion resource (vocoder, codec): a folder relative to this module if it exists, else a Hub id."""
    local = (SPEECH_DIR / value).resolve()
    return local if local.exists() else download(value, patterns=patterns)


def torch_device(torch, settings: ModelSettings) -> str:
    return str(settings.option("device") or ("cuda" if torch.cuda.is_available() else "cpu"))
