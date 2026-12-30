"""The Spark-TTS voice of a recording: 32 numbers.

    python -m pipeline.speech.voice recording.wav                      # prints the 32 global tokens
    python -m pipeline.speech.voice recording.wav --name "Femme 7"     # also stores the voice in voix_spark.json

Spark-TTS does not keep a voice in its weights: the voice is 32 "global" tokens read by the language model before
it writes the speech. Any recording of a few seconds (16-bit WAV, one speaker) gives such a voice. Once stored, it
is selected in ``configs/inference.toml`` with ``voice = "Femme 7"``; without storing it, ``voice_audio =
"path/to/recording.wav"`` uses the recording directly.
"""
from __future__ import annotations

import argparse
import json
import tomllib
from pathlib import Path

from pipeline.speech.config import DEFAULT_INFERENCE_CONFIG, SPEECH_DIR, _model_settings
from pipeline.speech.engines.spark import SparkSynthesizer


def spark_settings(lang: str = "fon"):
    """Settings of the Spark-TTS engine of ``lang``, whatever engine is active in the configuration."""
    with DEFAULT_INFERENCE_CONFIG.open("rb") as f:
        table = dict(tomllib.load(f)["models"][lang])
    return _model_settings(lang, {**table, "engine": "spark"}, SPEECH_DIR)


def main() -> None:
    parser = argparse.ArgumentParser(description="Global tokens (the voice) of a recording, for Spark-TTS.")
    parser.add_argument("recording", help="16-bit WAV file, a few seconds of one speaker")
    parser.add_argument("--name", help="store the voice under this name in voix_spark.json of the model folder")
    args = parser.parse_args()

    settings = spark_settings()
    synthesizer = SparkSynthesizer.load(settings)
    tokens = synthesizer.voice_from_audio(args.recording)
    synthesizer.close()
    print(json.dumps(tokens))
    if args.name:
        if not settings.is_local:
            raise SystemExit("the model comes from Hugging Face: copy the tokens above into your own voice file")
        stored = Path(settings.location) / "voix_spark.json"
        voices = json.loads(stored.read_text(encoding="utf-8")) if stored.is_file() else []
        voices = [v for v in voices if v["nom"] != args.name] + [{"nom": args.name, "jetons_globaux": tokens}]
        stored.write_text(json.dumps(voices, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"stored as '{args.name}' in {stored.name} ({len(voices)} voices)")


if __name__ == "__main__":
    main()
