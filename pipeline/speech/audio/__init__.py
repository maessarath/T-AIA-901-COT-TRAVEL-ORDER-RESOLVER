"""Audio output in the pipeline format (WAV, 16 kHz, mono, 16-bit)."""
from __future__ import annotations

from pipeline.speech.audio.wav import read_wav, silence, to_pcm16, write_wav

__all__ = ["read_wav", "silence", "to_pcm16", "write_wav"]
