"""F5-TTS synthesizer: flow matching.

The model starts from noise shaped like the mel-spectrogram of the sentence and moves it, step by step, toward
speech. The voice comes from a short reference recording that the model continues: the reference and its text are
placed before the sentence to say. A public vocoder (Vocos) turns the mel-spectrogram into a waveform.

Model folder: ``model.safetensors``, ``vocab.txt``, ``reference.wav``, ``reglages.json`` (architecture and the text
of the reference).
"""
from __future__ import annotations

import json
import re
import unicodedata

import numpy as np

from pipeline.speech.audio.wav import read_wav, resample
from pipeline.speech.config import SPEECH_DIR, ModelSettings
from pipeline.speech.engines.base import BaseSynthesizer
from pipeline.speech.engines.hub import model_dir, require, resource, torch_device

_DEFAULT_VOCODER = "charactr/vocos-mel-24khz"
_MEL = dict(n_fft=1024, hop_length=256, win_length=1024, n_mel_channels=100, target_sample_rate=24000,
            mel_spec_type="vocos")
_QUOTES = re.compile(r'["\u201c\u201d\u00ab\u00bb]')


def _symbols(text: str) -> list[str]:
    """Same form as in training: lowercase, no quotation marks, tones separated from their letter (NFD)."""
    text = _QUOTES.sub("", unicodedata.normalize("NFC", text).lower())
    return list(unicodedata.normalize("NFD", re.sub(r"\s+", " ", text).strip()))


def _letters(symbols: list[str]) -> int:
    """Tone marks take no time: only letters count when estimating the duration."""
    return max(1, sum(1 for c in symbols if not unicodedata.combining(c)))


class F5Synthesizer(BaseSynthesizer):
    sample_rate = 24000
    french = "keep"            # trained with the original French spelling of loanwords

    def __init__(self, model, vocoder, reference_mel, reference_symbols: list[str], vocab: frozenset[str],
                 settings: ModelSettings, device: str):
        self.model = model
        self.vocoder = vocoder
        self.reference_mel = reference_mel
        self.reference_symbols = reference_symbols
        self.vocab = vocab
        self.settings = settings
        self.device = device

    @classmethod
    def load(cls, settings: ModelSettings, device: str | None = None) -> F5Synthesizer:
        torch, f5, safetensors, vocos = require("torch", "f5_tts.model", "safetensors.torch", "vocos")
        folder = model_dir(settings, "vocab.txt")
        device = device or torch_device(torch, settings)
        recipe = json.loads((folder / "reglages.json").read_text(encoding="utf-8"))
        symbols = (folder / "vocab.txt").read_text(encoding="utf-8").split("\n")[:-1]
        index = {symbol: i for i, symbol in enumerate(symbols)}

        transformer = f5.DiT(**recipe["arch"], text_num_embeds=len(symbols), mel_dim=100)
        model = f5.CFM(transformer=transformer, mel_spec_kwargs=_MEL, vocab_char_map=index)
        missing, unexpected = model.load_state_dict(safetensors.load_file(folder / "model.safetensors"), strict=False)
        if unexpected or any(not key.startswith("mel_spec.") for key in missing):
            raise RuntimeError(f"F5-TTS weights do not match the architecture: {missing[:3]} {unexpected[:3]}")
        model = model.to(device).eval()

        vocoder_dir = resource(str(settings.option("vocoder", _DEFAULT_VOCODER)))
        vocoder = vocos.Vocos.from_hparams(str(vocoder_dir / "config.yaml"))
        vocoder.load_state_dict(torch.load(vocoder_dir / "pytorch_model.bin", map_location="cpu", weights_only=True))
        vocoder = vocoder.to(device).eval()

        # The voice is the reference recording: another voice = another recording and its exact text.
        reference = settings.option("reference_audio")
        reference_text = settings.option("reference_text") or recipe["texte_reference"]
        waveform, rate = read_wav((SPEECH_DIR / str(reference)).resolve() if reference else folder / "reference.wav")
        waveform = resample(waveform, rate, cls.sample_rate)
        reference_mel = model.mel_spec(torch.from_numpy(waveform)[None].to(device)).permute(0, 2, 1)
        vocab = frozenset(symbol for symbol in symbols if len(symbol) == 1)
        return cls(model, vocoder, reference_mel, _symbols(str(reference_text)), vocab, settings, device)

    def synthesize(self, text: str) -> np.ndarray:
        import torch

        symbols = _symbols(text)
        frames = self.reference_mel.shape[1]
        # Same speaking rate as the reference: frames per letter of the reference, times the letters to say.
        rate = float(self.settings.speaking_rate)
        duration = frames + int(frames / _letters(self.reference_symbols) * _letters(symbols) / rate)
        with torch.inference_mode():
            mel, _ = self.model.sample(
                cond=self.reference_mel, text=[self.reference_symbols + [" "] + symbols], duration=duration,
                steps=int(self.settings.option("steps", 32)),
                cfg_strength=float(self.settings.option("cfg_strength", 2.0)),
                sway_sampling_coef=-1.0, seed=self.settings.seed)
            waveform = self.vocoder.decode(mel[:, frames:].permute(0, 2, 1).float())
        return waveform[0].cpu().numpy()
