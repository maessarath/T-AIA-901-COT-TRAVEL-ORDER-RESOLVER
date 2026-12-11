"""Unit tests of the speech audio output (pipeline/speech/audio)."""
from __future__ import annotations

import wave

import pytest

np = pytest.importorskip("numpy")

from pipeline.contract import SAMPLE_RATE  # noqa: E402
from pipeline.speech.audio import read_wav, silence, to_pcm16, write_wav  # noqa: E402


def sine(seconds: float, rate: int, amplitude: float = 0.5, freq: float = 220.0) -> np.ndarray:
    t = np.arange(int(seconds * rate)) / rate
    return (amplitude * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def test_written_file_follows_the_contract(tmp_path):
    info = write_wav(tmp_path / "req.wav", sine(1.0, SAMPLE_RATE), SAMPLE_RATE)
    with wave.open(info["audio_path"], "rb") as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
        assert w.getnframes() == 16000
    assert info["duration_s"] == 1.0
    assert not list(tmp_path.glob("*.part"))


def test_resampled_to_16_khz(tmp_path):
    pytest.importorskip("scipy")
    info = write_wav(tmp_path / "a.wav", sine(1.0, 22050), 22050)
    samples, rate = read_wav(info["audio_path"])
    assert rate == SAMPLE_RATE
    assert abs(len(samples) - SAMPLE_RATE) <= 1


def test_round_trip_keeps_the_signal(tmp_path):
    original = sine(0.5, SAMPLE_RATE)
    samples, _ = read_wav(write_wav(tmp_path / "b.wav", original, SAMPLE_RATE)["audio_path"])
    assert np.max(np.abs(samples - original)) < 1e-3


def test_loud_audio_is_scaled_not_clipped():
    pcm = to_pcm16(sine(0.1, SAMPLE_RATE, amplitude=3.0), SAMPLE_RATE)
    assert np.max(np.abs(pcm)) <= int(0.95 * 32767) + 1


def test_quiet_audio_is_not_amplified():
    pcm = to_pcm16(sine(0.1, SAMPLE_RATE, amplitude=0.1), SAMPLE_RATE)
    assert np.max(np.abs(pcm)) <= int(0.1 * 32767) + 1


def test_batch_dimension_is_accepted():
    assert to_pcm16(sine(0.1, SAMPLE_RATE)[None, :], SAMPLE_RATE).ndim == 1


@pytest.mark.parametrize("bad", [np.zeros(0), np.array([0.0, np.nan]), np.zeros((2, 10))])
def test_invalid_waveforms_are_rejected(bad):
    with pytest.raises(ValueError):
        to_pcm16(bad, SAMPLE_RATE)


def test_silence_length():
    assert len(silence(0.5)) == 8000
