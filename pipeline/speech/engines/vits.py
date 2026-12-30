"""VITS synthesizer: one network from text to waveform.

Works with any VITS checkpoint saved in the Hugging Face format: the MMS-TTS base models and our fine-tuned fon
model. The fine-tuned fon model has several voices; ``speaker_id`` in the configuration picks one (``voix.json`` in
the model folder lists them).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from pipeline.speech.config import ModelSettings
from pipeline.speech.engines.base import BaseSynthesizer
from pipeline.speech.engines.hub import download, model_dir, require, torch_device


class VitsSynthesizer(BaseSynthesizer):
    french = "respell"         # the fon model only knows fon letters

    def __init__(self, model, tokenizer, settings: ModelSettings, device: str, speakers: list[str] | None = None):
        self.model = model
        self.tokenizer = tokenizer
        self.settings = settings
        self.device = device
        self.sample_rate: int = int(model.config.sampling_rate)
        # Single characters only: special tokens such as "<unk>" are not text symbols.
        self.vocab: frozenset[str] = frozenset(k for k in tokenizer.get_vocab() if len(k) == 1)
        self.speakers = speakers or []
        self.speaker_id = None
        if int(getattr(model.config, "num_speakers", 1) or 1) > 1:
            wanted = settings.option("speaker_id", 0)      # a number, or a name of voix.json such as "JML_S082"
            self.speaker_id = self.speakers.index(wanted) if isinstance(wanted, str) else int(wanted)

    def voices(self) -> list[str]:
        return list(self.speakers)

    @classmethod
    def load(cls, settings: ModelSettings, device: str | None = None) -> VitsSynthesizer:
        torch, transformers = require("torch", "transformers")
        location = str(model_dir(settings, "config.json")) if settings.is_local else settings.location
        device = device or torch_device(torch, settings)
        tokenizer = transformers.AutoTokenizer.from_pretrained(location, revision=settings.option("revision"))
        model = transformers.VitsModel.from_pretrained(location, revision=settings.option("revision")).to(device).eval()
        # VitsModel reads these attributes at every forward pass.
        model.noise_scale = settings.noise_scale
        model.noise_scale_duration = settings.noise_scale_duration
        model.speaking_rate = settings.speaking_rate
        # voix.json (names of the voices) only exists in our fine-tuned model; on the Hub it is fetched on its own.
        folder = Path(location) if settings.is_local else download(location, settings.option("revision"), ["voix.json"])
        names = folder / "voix.json"
        speakers = json.loads(names.read_text(encoding="utf-8")) if names.is_file() else None
        return cls(model, tokenizer, settings, device, speakers)

    def synthesize(self, text: str) -> np.ndarray:
        import torch

        inputs = self.tokenizer(text, return_tensors="pt").to(self.device)
        if inputs["input_ids"].shape[-1] == 0:
            raise ValueError("no symbol of the text is known to the model")
        devices = [torch.device(self.device).index or 0] if self.device.startswith("cuda") else []
        # VITS samples noise: a fixed seed, in a forked RNG state, gives reproducible audio
        # without changing the random state of the rest of the process.
        with torch.random.fork_rng(devices=devices), torch.inference_mode():
            torch.manual_seed(self.settings.seed)
            waveform = self.model(**inputs, speaker_id=self.speaker_id).waveform
        return waveform[0].float().cpu().numpy()
