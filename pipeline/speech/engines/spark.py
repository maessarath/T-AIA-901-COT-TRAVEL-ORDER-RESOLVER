"""Spark-TTS synthesizer: a language model writes audio tokens one by one, the BiCodec codec turns them into sound.

- The language model (Qwen2.5-0.5B) is ours, fine-tuned on fon. It reads the text and the 32 "global" tokens that
  describe the voice, then writes "semantic" tokens: 50 per second of speech, each one of 8192 values.
- BiCodec is the public codec, never modified. Its code is not a pip package: the Spark-TTS repository is cloned
  once, at a pinned commit, into ``artifacts/third_party``.
- Speed: if a ``llama-server`` binary (llama.cpp) and a GGUF file of the model are available, the language model
  runs in llama.cpp, several times faster on a CPU. Otherwise it runs in PyTorch.

Model folder: ``config.json``, ``model.safetensors``, tokenizer files, ``voix_cible.json`` (the test voice) and
optionally ``voix_spark.json`` (other voices) and ``spark-q8.gguf`` / ``spark-f16.gguf``.
"""
from __future__ import annotations

import atexit
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

from pipeline.speech.audio.wav import read_wav, resample
from pipeline.speech.config import SPEECH_DIR, ModelSettings
from pipeline.speech.engines.base import BaseSynthesizer
from pipeline.speech.engines.hub import model_dir, require, resource

_CODE_REPO = "https://github.com/SparkAudio/Spark-TTS"
_CODE_COMMIT = "2f1ea9082400547242641f5271b6f941c9f439d1"      # the commit used for training
_DEFAULT_CODE_DIR = "artifacts/third_party/Spark-TTS"
_DEFAULT_CODEC = "unsloth/Spark-TTS-0.5B"                      # only its BiCodec folder is downloaded
_AUDIO_VALUES = 8192                                          # size of the semantic codebook
_QUOTES = re.compile(r'["\u201c\u201d\u00ab\u00bb]')


def _spark_code(settings: ModelSettings) -> Path:
    """Folder of the Spark-TTS source code, cloned on first use."""
    folder = (SPEECH_DIR / str(settings.option("code_dir", _DEFAULT_CODE_DIR))).resolve()
    if not (folder / "sparktts").is_dir():
        folder.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", _CODE_REPO, str(folder)], check=True)
        subprocess.run(["git", "-C", str(folder), "checkout", "-q", _CODE_COMMIT], check=True)
    return folder


class SparkSynthesizer(BaseSynthesizer):
    sample_rate = 16000
    vocab = None               # a subword tokenizer reads any text: nothing is dropped by the front-end
    french = "keep"            # trained with the original French spelling of loanwords

    def __init__(self, tokenizer, codec, voice: list[int], settings: ModelSettings, model=None, server_port=None,
                 voice_names: list[str] | None = None):
        import torch

        self.tokenizer = tokenizer
        self.codec = codec
        self.voice = voice
        self.voice_names = voice_names or []
        self.settings = settings
        self.model = model                    # PyTorch language model, or None when llama.cpp is used
        self.server_port = server_port
        self._server = None
        # Of the 165 000 tokens of the vocabulary, only the 8192 audio tokens and the two end tokens can come next.
        names = [f"<|bicodec_semantic_{i}|>" for i in range(_AUDIO_VALUES)] + ["<|end_semantic_token|>", "<|im_end|>"]
        self.allowed = torch.tensor(tokenizer.convert_tokens_to_ids(names))
        self.head = None if model is None else model.lm_head.weight[self.allowed].detach().clone()

    # ------------------------------------------------------------------ loading

    @classmethod
    def load(cls, settings: ModelSettings) -> SparkSynthesizer:
        torch, transformers = require("torch", "transformers")
        folder = model_dir(settings, "config.json")
        sys.path.append(str(_spark_code(settings)))
        from sparktts.models.bicodec import BiCodec

        codec_dir = resource(str(settings.option("codec", _DEFAULT_CODEC)), patterns=["BiCodec/*"]) / "BiCodec"
        codec = BiCodec.load_from_checkpoint(codec_dir).eval()
        tokenizer = transformers.AutoTokenizer.from_pretrained(folder)
        voice, names = cls._voice(folder, settings)

        server = settings.option("llama_server")
        gguf = folder / str(settings.option("gguf", "spark-q8.gguf"))
        if server and (SPEECH_DIR / str(server)).resolve().is_file() and gguf.is_file():
            synthesizer = cls(tokenizer, codec, voice, settings, server_port=int(settings.option("port", 8099)),
                              voice_names=names)
            synthesizer._start_server((SPEECH_DIR / str(server)).resolve(), gguf)
        else:
            model = transformers.AutoModelForCausalLM.from_pretrained(folder, torch_dtype=torch.float32).eval()
            synthesizer = cls(tokenizer, codec, voice, settings, model=model, voice_names=names)
        recording = settings.option("voice_audio")           # a recording of the wanted voice, instead of a stored one
        if recording:
            synthesizer.voice = synthesizer.voice_from_audio((SPEECH_DIR / str(recording)).resolve())
        return synthesizer

    # ------------------------------------------------------------------ voices

    @staticmethod
    def _voice(folder: Path, settings: ModelSettings) -> tuple[list[int], list[str]]:
        """The 32 global tokens of the chosen voice, and the names of the stored voices.

        ``voice`` in the configuration is a number or a part of a name of ``voix_spark.json``
        (``voice = "Femme 1"``). Without it, the voice is the test voice of ``voix_cible.json``."""
        stored = folder / "voix_spark.json"
        voices = json.loads(stored.read_text(encoding="utf-8")) if stored.is_file() else []
        names = [v["nom"] for v in voices]
        wanted = settings.option("voice")
        if wanted is None:
            return list(json.loads((folder / "voix_cible.json").read_text(encoding="utf-8"))["jetons_globaux"]), names
        if isinstance(wanted, str):
            matches = [i for i, name in enumerate(names) if wanted.lower() in name.lower()]
            if not matches:
                raise ValueError(f"no voice named '{wanted}' (available: {', '.join(names)})")
            wanted = matches[0]
        return list(voices[int(wanted)]["jetons_globaux"]), names

    def voices(self) -> list[str]:
        return list(self.voice_names)

    def voice_from_audio(self, path: str | Path) -> list[int]:
        """The 32 global tokens of the voice heard in a recording (16-bit WAV, a few seconds of one speaker).

        Only the "who speaks" branch of BiCodec is used: the first 6 seconds become a mel-spectrogram, the speaker
        encoder sums it up in 32 vectors, and each vector is rounded to one of 4096 values."""
        import torch
        from sparktts.utils.audio import audio_volume_normalize

        waveform, rate = read_wav(path)
        waveform = audio_volume_normalize(resample(waveform, rate, self.sample_rate))
        length = 6 * self.sample_rate // 320 * 320             # 6 s, a whole number of codec frames
        if len(waveform) < length:                             # short recording: repeated, as in Spark-TTS
            waveform = np.tile(waveform, length // len(waveform) + 1)
        clip = torch.from_numpy(np.ascontiguousarray(waveform[:length]))[None].float()
        with torch.inference_mode():
            mel = self.codec.mel_transformer(clip).squeeze(1)
            tokens = self.codec.speaker_encoder.tokenize(mel.transpose(1, 2))
        return [int(t) for t in tokens.squeeze().tolist()]

    # ------------------------------------------------------------------ llama.cpp server

    def _ask(self, route: str, body: dict | None = None):
        """One request to the local llama.cpp server; None if it does not answer."""
        try:
            request = urllib.request.Request(f"http://127.0.0.1:{self.server_port}{route}",
                                             data=json.dumps(body).encode() if body else None,
                                             headers={"Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(request, timeout=900 if body else 2).read())
        except OSError:
            return None

    def _start_server(self, binary: Path, gguf: Path) -> None:
        if self._ask("/health"):               # a server started earlier is still running: reuse it
            return
        self._server = subprocess.Popen(
            [str(binary), "-m", str(gguf), "--port", str(self.server_port), "--host", "127.0.0.1",
             "-c", "2048", "-t", str(self.settings.option("threads", 4)), "--no-webui"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        atexit.register(self.close)
        for _ in range(240):
            if self._ask("/health"):
                return
            time.sleep(0.5)
        raise RuntimeError("the llama.cpp server did not start")

    def close(self) -> None:
        if self._server:
            self._server.terminate()
            self._server.wait()
            self._server = None

    # ------------------------------------------------------------------ synthesis

    def synthesize(self, text: str) -> np.ndarray:
        import torch

        text = _QUOTES.sub("", text).strip()
        prompt = ("<|task_tts|><|start_content|>" + text + "<|end_content|><|start_global_token|>"
                  + "".join(f"<|bicodec_global_{i}|>" for i in self.voice)
                  + "<|end_global_token|><|start_semantic_token|>")
        input_ids = self.tokenizer([prompt], return_tensors="pt").input_ids
        temperature = float(self.settings.option("temperature", 0.6))
        top_k = int(self.settings.option("top_k", 50))
        limit = int(self.settings.option("max_tokens", 1500))     # 1500 tokens = 30 s of speech
        if self.model is None:
            tokens = self._write_with_llama(input_ids, temperature, top_k, limit)
        else:
            tokens = self._write_with_torch(input_ids, temperature, top_k, limit)
        if not tokens:
            raise ValueError("the language model wrote no audio token")
        with torch.inference_mode():
            waveform = self.codec.detokenize(torch.tensor([tokens]), torch.tensor([[self.voice]]))
        return waveform.squeeze().float().cpu().numpy()

    def _write_with_llama(self, input_ids, temperature: float, top_k: int, limit: int) -> list[int]:
        answer = self._ask("/completion", {
            "prompt": input_ids[0].tolist(), "n_predict": limit, "temperature": temperature, "top_k": top_k,
            "samplers": ["top_k", "temperature"], "seed": self.settings.seed, "return_tokens": True,
            "cache_prompt": False})
        if answer is None:
            raise RuntimeError("the llama.cpp server does not answer")
        first = int(self.allowed[0])
        return [t - first for t in answer["tokens"] if 0 <= t - first < _AUDIO_VALUES]

    def _write_with_torch(self, input_ids, temperature: float, top_k: int, limit: int) -> list[int]:
        import torch

        tokens: list[int] = []
        memory = None
        with torch.random.fork_rng(), torch.inference_mode():
            torch.manual_seed(self.settings.seed)
            while len(tokens) < limit:
                output = self.model.model(input_ids=input_ids, past_key_values=memory, use_cache=True)
                memory = output.past_key_values
                # Scores of the allowed tokens only, then a draw among the top_k best at this temperature.
                scores, ranks = torch.topk(self.head @ output.last_hidden_state[0, -1] / temperature, top_k)
                chosen = ranks[torch.multinomial(scores.softmax(-1), 1)]
                if chosen >= _AUDIO_VALUES:           # one of the two end tokens
                    break
                tokens.append(int(chosen))
                input_ids = self.allowed[chosen][None]
        return tokens
