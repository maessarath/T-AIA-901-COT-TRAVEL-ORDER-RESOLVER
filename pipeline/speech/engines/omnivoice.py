"""OmniVoice synthesizer: masked audio tokens.

All the audio tokens of the sentence start hidden (8 codebooks at 25 frames per second). A bidirectional
transformer uncovers them in a few passes, the most certain ones first. The voice comes from a reference recording
and its text.

Model folder: the merged model written by ``omnivoice-merge-lora`` (base model plus our LoRA adapter),
``reference.wav`` and ``reference.txt``.

Needs the ``omnivoice`` package installed from its git repository (see requirements.txt). Meant for a GPU: this
engine has been measured on a T4 only.
"""
from __future__ import annotations

import numpy as np

from pipeline.speech.config import SPEECH_DIR, ModelSettings
from pipeline.speech.engines.base import BaseSynthesizer
from pipeline.speech.engines.hub import model_dir, require, torch_device


class OmniVoiceSynthesizer(BaseSynthesizer):
    vocab = None               # the model has its own text tokenizer: nothing is dropped by the front-end
    french = "keep"            # trained with the original French spelling of loanwords

    def __init__(self, model, voice_prompt, settings: ModelSettings):
        self.model = model
        self.voice_prompt = voice_prompt
        self.settings = settings
        self.sample_rate: int = int(model.sampling_rate)

    @classmethod
    def load(cls, settings: ModelSettings, device: str | None = None) -> OmniVoiceSynthesizer:
        torch, omnivoice = require("torch", "omnivoice")
        folder = model_dir(settings, "reference.wav")
        device = device or torch_device(torch, settings)
        on_gpu = device.startswith("cuda")
        model = omnivoice.OmniVoice.from_pretrained(str(folder), device_map="cuda:0" if on_gpu else "cpu",
                                                    dtype=torch.float16 if on_gpu else torch.float32)
        # The voice is the reference recording: another voice = another recording and its exact text.
        reference = settings.option("reference_audio")
        audio = (SPEECH_DIR / str(reference)).resolve() if reference else folder / "reference.wav"
        reference_text = settings.option("reference_text") or (folder / "reference.txt").read_text(encoding="utf-8")
        voice_prompt = model.create_voice_clone_prompt(ref_audio=str(audio), ref_text=str(reference_text).strip())
        return cls(model, voice_prompt, settings)

    def synthesize(self, text: str) -> np.ndarray:
        import torch

        with torch.random.fork_rng(), torch.inference_mode():
            torch.manual_seed(self.settings.seed)
            waveform = self.model.generate(text=text, voice_clone_prompt=self.voice_prompt,
                                           num_step=int(self.settings.option("steps", 32)),
                                           guidance_scale=float(self.settings.option("guidance", 2.0)))[0]
        return np.asarray(waveform, dtype=np.float32).squeeze()
