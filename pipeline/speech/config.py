"""Typed settings loaded from ``configs/*.toml`` (standard library ``tomllib``, no extra dependency).

``InferenceConfig`` maps each language to a ``ModelSettings``: where the weights are (a local folder of this
module or a Hugging Face model id) and how to sample from the model.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

SPEECH_DIR = Path(__file__).resolve().parent
CONFIG_DIR = SPEECH_DIR / "configs"
DEFAULT_INFERENCE_CONFIG = CONFIG_DIR / "inference.toml"


class ConfigError(ValueError):
    """The configuration file is missing a key or holds an invalid value."""


@dataclass(frozen=True)
class ModelSettings:
    lang: str
    location: str            # absolute folder path (local model) or Hugging Face model id
    is_local: bool
    noise_scale: float = 0.667
    noise_scale_duration: float = 0.8
    speaking_rate: float = 1.0
    seed: int = 0            # fixed seed: the same text always gives the same audio


@dataclass(frozen=True)
class InferenceConfig:
    models: dict[str, ModelSettings]

    @property
    def languages(self) -> tuple[str, ...]:
        return tuple(self.models)


def _model_settings(lang: str, table: dict, base_dir: Path) -> ModelSettings:
    has_path, has_hub = "path" in table, "hub_id" in table
    if has_path == has_hub:
        raise ConfigError(f"[models.{lang}] needs exactly one of 'path' or 'hub_id'.")
    if has_path:
        location, is_local = str((base_dir / table["path"]).resolve()), True
    else:
        location, is_local = str(table["hub_id"]), False

    try:
        settings = ModelSettings(
            lang=lang,
            location=location,
            is_local=is_local,
            noise_scale=float(table.get("noise_scale", 0.667)),
            noise_scale_duration=float(table.get("noise_scale_duration", 0.8)),
            speaking_rate=float(table.get("speaking_rate", 1.0)),
            seed=int(table.get("seed", 0)),
        )
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"[models.{lang}] invalid value: {exc}") from exc
    if settings.speaking_rate <= 0 or settings.noise_scale < 0 or settings.noise_scale_duration < 0:
        raise ConfigError(f"[models.{lang}] speaking_rate must be > 0 and noise scales >= 0.")
    return settings


def load_inference_config(path: str | Path = DEFAULT_INFERENCE_CONFIG) -> InferenceConfig:
    """Read the inference settings. Relative model paths are resolved from this module's folder."""
    path = Path(path)
    with path.open("rb") as f:
        data = tomllib.load(f)
    tables = data.get("models")
    if not isinstance(tables, dict) or not tables:
        raise ConfigError(f"{path.name}: no [models.<lang>] table.")
    return InferenceConfig(models={lang: _model_settings(lang, table, SPEECH_DIR) for lang, table in tables.items()})
