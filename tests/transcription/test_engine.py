"""Tests du moteur sans le vrai modèle : un faux modèle acoustique « entend » un texte donné."""
import sys
import unicodedata
import wave
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.transcription.city_finder import CityFinder  # noqa: E402
from pipeline.transcription.ctc_decoder import BeamDecoder  # noqa: E402
from pipeline.transcription.engine import SAMPLE_RATE, SpeechToText, normalize, read_wav  # noqa: E402

SYMBOLS = ["[PAD]", "[UNK]", "|", "'", ",", ".", "?"] + list("abcdefghijklmnopqrstuvwxyz") + ["ɔ", "ɖ", "ɛ"]
SYMBOLS += [chr(x) for x in (0x300, 0x301, 0x302, 0x304, 0x308, 0x30C, 0x323, 0x327)]
VOCAB = {s: i for i, s in enumerate(SYMBOLS)}
ONE_SECOND = np.zeros(SAMPLE_RATE, dtype=np.float32)


def engine_hearing(text):
    ids = [VOCAB[c] for c in unicodedata.normalize("NFD", text).replace(" ", "|")]
    rows = np.full((2 * len(ids) + 1, len(VOCAB)), 0.1 / (len(VOCAB) - 1))
    for t, i in enumerate([x for k in ids for x in (0, k)] + [0]):
        rows[t, i] = 0.9
    stt = SpeechToText.__new__(SpeechToText)
    stt.acoustic = lambda audio: np.log(rows)
    stt.decoder = BeamDecoder(VOCAB)
    stt.finder = CityFinder(VOCAB, [["Lokossa"], ["Savè"]])
    return stt


def test_text_and_city():
    result = engine_hearing("je vais à lo cosa.")(ONE_SECOND)
    assert result.text == "je vais à Lokossa." and result.cities == ["Lokossa"]
    assert result.heard == "je vais à lo cosa."
    assert set(result.seconds) == {"acoustique", "décodeur", "villes"}


@pytest.mark.parametrize("heard", ["", ".", "? ,"])
def test_nothing_understood_gives_empty_text(heard):
    assert engine_hearing(heard)(ONE_SECOND).text == ""


def test_too_short_and_too_long():
    stt = engine_hearing("oui")
    assert stt(np.zeros(100, dtype=np.float32)).text == ""
    with pytest.raises(ValueError, match="découpe"):
        stt(np.zeros(31 * SAMPLE_RATE, dtype=np.float32))


def test_silence_is_normalized_without_error():
    assert np.isfinite(normalize(ONE_SECOND)).all()


def test_read_wav_checks_the_contract(tmp_path):
    for rate, good in [(16_000, True), (44_100, False)]:
        path = tmp_path / f"{rate}.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes(np.array([0, 16384, -32768], dtype=np.int16).tobytes())
        if good:
            assert read_wav(path).tolist() == [0.0, 0.5, -1.0]
        else:
            with pytest.raises(ValueError, match="16 kHz"):
                read_wav(path)
