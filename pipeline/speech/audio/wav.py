"""WAV input and output in the pipeline format: 16 kHz, mono, 16-bit PCM (``pipeline.contract``).

The TTS models return a float waveform (values around -1 to 1) at their own sample rate. Before writing:
- the waveform is flattened to one channel and checked (no NaN, not empty);
- it is resampled to 16 kHz if needed (polyphase filter, which avoids aliasing);
- it is scaled down only if its peak would clip; quiet audio is never amplified;
- it is converted to 16-bit integers.
The file is written to a temporary name, then renamed: a reader never sees a half-written WAV.
"""
from __future__ import annotations

import os
import wave
from math import gcd
from pathlib import Path

import numpy as np

from pipeline.contract import CHANNELS, SAMPLE_RATE, SAMPLE_WIDTH_BYTES

_PCM16_MAX = 32767
_DEFAULT_PEAK = 0.95


def resample(waveform: np.ndarray, source_rate: int, target_rate: int = SAMPLE_RATE) -> np.ndarray:
    if source_rate == target_rate:
        return waveform
    from scipy.signal import resample_poly

    factor = gcd(source_rate, target_rate)
    return resample_poly(waveform, target_rate // factor, source_rate // factor).astype(np.float32)


def to_pcm16(waveform, source_rate: int, target_rate: int = SAMPLE_RATE, peak: float = _DEFAULT_PEAK) -> np.ndarray:
    """Converts a float waveform into 16-bit samples at ``target_rate``."""
    samples = np.asarray(waveform, dtype=np.float32).squeeze()
    if samples.ndim != 1:
        raise ValueError(f"expected a mono waveform, got shape {samples.shape}")
    if samples.size == 0:
        raise ValueError("empty waveform")
    if not np.all(np.isfinite(samples)):
        raise ValueError("waveform contains NaN or infinite values")
    samples = resample(samples, source_rate, target_rate)
    loudest = float(np.max(np.abs(samples)))
    if loudest > peak:
        samples = samples * (peak / loudest)
    return np.round(samples * _PCM16_MAX).astype("<i2")


def write_wav(path: str | Path, waveform, sample_rate: int) -> dict:
    """Writes ``waveform`` (float, at ``sample_rate``) as a pipeline WAV. Returns its path and duration."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = to_pcm16(waveform, sample_rate)
    partial = path.with_name(path.name + ".part")
    with wave.open(str(partial), "wb") as out:
        out.setnchannels(CHANNELS)
        out.setsampwidth(SAMPLE_WIDTH_BYTES)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(pcm.tobytes())
    os.replace(partial, path)
    return {"audio_path": str(path), "duration_s": round(len(pcm) / SAMPLE_RATE, 3), "sample_rate": SAMPLE_RATE}


def read_wav(path: str | Path) -> tuple[np.ndarray, int]:
    """Reads a 16-bit PCM WAV; returns a float32 mono waveform in [-1, 1] and its sample rate."""
    with wave.open(str(path), "rb") as inp:
        if inp.getsampwidth() != 2:
            raise ValueError(f"{path}: expected 16-bit PCM")
        rate, channels = inp.getframerate(), inp.getnchannels()
        samples = np.frombuffer(inp.readframes(inp.getnframes()), dtype="<i2").astype(np.float32) / _PCM16_MAX
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return samples, rate


def silence(duration_s: float, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    return np.zeros(int(round(duration_s * sample_rate)), dtype=np.float32)
