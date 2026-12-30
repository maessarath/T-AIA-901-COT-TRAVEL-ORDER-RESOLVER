"""SpeechT5 synthesizer: text to mel-spectrogram (SpeechT5), then mel to waveform (HiFi-GAN vocoder).

The acoustic model is ours (fine-tuned on fon); the vocoder is the public one, left as is. The voice is not in the
weights: it is a speaker embedding (x-vector) stored next to the model and given at every synthesis.

Model folder: ``config.json``, ``model.safetensors``, ``vocab.json`` (one symbol per character, tones as separate
combining marks), ``xvector_locuteur.pt``.
"""
from __future__ import annotations

import json
import unicodedata

import numpy as np

from pipeline.speech.config import ModelSettings
from pipeline.speech.engines.base import BaseSynthesizer
from pipeline.speech.engines.hub import model_dir, require, resource, torch_device

_SPACE = "\u2581"          # the SentencePiece word-boundary symbol stands for a space in the vocabulary
_DEFAULT_VOCODER = "microsoft/speecht5_hifigan"


class SpeechT5Synthesizer(BaseSynthesizer):
    sample_rate = 16000
    french = "respell"         # the model only knows fon letters

    def __init__(self, model, vocoder, token_ids: dict[str, int], speaker, settings: ModelSettings, device: str):
        self.model = model
        self.vocoder = vocoder
        self.token_ids = token_ids
        self.speaker = speaker
        self.settings = settings
        self.device = device
        self.vocab: frozenset[str] = frozenset(k for k in token_ids if len(k) == 1 and k != _SPACE) | {" "}

    @classmethod
    def load(cls, settings: ModelSettings, device: str | None = None) -> SpeechT5Synthesizer:
        torch, transformers = require("torch", "transformers")
        folder = model_dir(settings, "vocab.json")
        device = device or torch_device(torch, settings)
        token_ids = json.loads((folder / "vocab.json").read_text(encoding="utf-8"))
        model = transformers.SpeechT5ForTextToSpeech.from_pretrained(folder).to(device).eval()
        vocoder_dir = resource(str(settings.option("vocoder", _DEFAULT_VOCODER)))
        vocoder = transformers.SpeechT5HifiGan.from_pretrained(vocoder_dir).to(device).eval()
        speaker = torch.load(folder / str(settings.option("speaker_file", "xvector_locuteur.pt")),
                             map_location=device, weights_only=True).float()
        return cls(model, vocoder, token_ids, speaker, settings, device)

    def synthesize(self, text: str) -> np.ndarray:
        import torch

        # Same form as in training: tones separated from their letter (NFD), one id per character.
        symbols = unicodedata.normalize("NFD", text.replace('"', ""))      # quotation marks were removed in training
        unknown = self.token_ids["<unk>"]
        ids = [self.token_ids.get(_SPACE if c == " " else c, unknown) for c in symbols] + [self.token_ids["</s>"]]
        with torch.inference_mode():
            waveform = self.model.generate_speech(torch.tensor([ids], device=self.device), self.speaker[None],
                                                  vocoder=self.vocoder,
                                                  maxlenratio=float(self.settings.option("maxlenratio", 12.0)))
        return waveform.float().cpu().numpy()
