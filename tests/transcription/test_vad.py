"""Découpage aux silences. Les probabilités de parole sont données à la main, sauf dans les deux derniers tests."""
import numpy as np
import pytest

pytest.importorskip("onnxruntime")
from pipeline.transcription.vad import FRAME, MAX_SEGMENT, SAMPLE_RATE, has_speech, speech_segments  # noqa: E402

PER_SECOND = SAMPLE_RATE / FRAME


def cut(*parts):
    """parts : (secondes, probabilité de parole). Rend les morceaux en secondes."""
    p = np.concatenate([np.full(round(s * PER_SECOND), v) for s, v in parts])
    return [(a / SAMPLE_RATE, b / SAMPLE_RATE) for a, b in speech_segments(np.zeros(len(p) * FRAME, np.float32), p)]


def test_silence_around_speech_is_removed():
    [(start, end)] = cut((2, 0.0), (3, 0.9), (2, 0.0))
    assert 1.6 < start < 2.0 and 5.0 < end < 5.4


def test_close_sentences_stay_together_and_far_ones_split():
    assert len(cut((2, 0.9), (0.6, 0.0), (2, 0.9))) == 1
    assert len(cut((2, 0.9), (3.0, 0.0), (2, 0.9))) == 2


def test_short_noise_is_ignored():
    assert cut((1, 0.0), (0.1, 0.9), (1, 0.0)) == []


def test_long_speech_is_cut_at_the_quietest_place_without_loss():
    pieces = cut((10, 0.9), (0.1, 0.4), (20, 0.9))
    assert all(b - a <= MAX_SEGMENT for a, b in pieces)
    assert 9.9 < pieces[0][1] < 10.2
    assert pieces[0][0] == 0 and all(x[1] == y[0] for x, y in zip(pieces, pieces[1:]))


def test_real_model_finds_no_speech_in_noise():
    noise = np.random.default_rng(0).normal(size=3 * SAMPLE_RATE).astype(np.float32)
    for audio in (np.zeros(3 * SAMPLE_RATE, np.float32), 0.05 * noise, np.zeros(0, np.float32)):
        assert speech_segments(audio) == [] and not has_speech(audio)
