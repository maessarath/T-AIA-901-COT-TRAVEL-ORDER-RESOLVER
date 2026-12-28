"""Le module branché sur le contrat, avec un faux moteur ; puis les exemples JSON."""
import json
import wave
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("onnxruntime")
import pipeline.transcription as step3  # noqa: E402
from pipeline.contract import new_request  # noqa: E402
from pipeline.transcription import vad  # noqa: E402
from pipeline.transcription.engine import Transcript  # noqa: E402

HERE = Path(__file__).parent


def request(tmp_path, seconds=8, code="fon"):
    path = tmp_path / "a.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16_000)
        w.writeframes(np.zeros(int(seconds * 16_000), dtype=np.int16).tobytes())
    req = new_request({"type": "audio", "source": "file", "audio_path": str(path)}, "req-test")
    req["language"] = {"code": code}
    return req


def install(monkeypatch, segments, texts):
    answers = iter(texts)
    monkeypatch.setattr(vad, "speech_segments", lambda audio: segments)
    monkeypatch.setattr(step3, "_engine", lambda: lambda audio: Transcript(next(answers), "brut", [], {"acoustique": 0.1}))


def test_segments_are_joined_in_order(monkeypatch, tmp_path):
    install(monkeypatch, [(0, 16_000), (32_000, 64_000)], ["je pars de cotonou.", "je vais à Parakou"])
    req = step3.run(request(tmp_path))
    assert req["status"] == "running"
    assert req["transcription"]["text"] == "Je pars de Cotonou. Je vais à Parakou"
    assert req["transcription"]["skipped"] is False
    assert [s["start"] for s in req["transcription"]["meta"]["segments"]] == [0.0, 2.0]
    assert req["transcription"]["meta"]["ms"]["acoustique"] == 200


@pytest.mark.parametrize("segments, texts", [([], []), ([(0, 16_000)], [""]), ([(0, 16_000)], [" . "])])
def test_nothing_understood_is_asr_empty(monkeypatch, tmp_path, segments, texts):
    install(monkeypatch, segments, texts)
    req = step3.run(request(tmp_path))
    assert (req["status"], req["error"]["code"], req["error"]["step"]) == ("error", "ASR_EMPTY", 3)
    assert req["transcription"]["text"] == ""


def test_only_its_own_block_is_written(monkeypatch, tmp_path):
    install(monkeypatch, [(0, 16_000)], ["oui"])
    before = request(tmp_path)
    after = step3.run(json.loads(json.dumps(before)))
    assert {k: v for k, v in after.items() if k != "transcription"} == before


def test_missing_model_gives_a_clear_error(monkeypatch, tmp_path):
    step3._engine.cache_clear()
    monkeypatch.setenv("STT_MODEL_DIR", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="README"):
        step3._engine()


@pytest.mark.parametrize("path", sorted(HERE.glob("in_*.json")), ids=lambda p: p.stem)
def test_json_examples(path):
    req, expected = json.loads(path.read_text(encoding="utf-8")), json.loads(path.with_name(path.name.replace("in_", "out_")).read_text(encoding="utf-8"))
    audio = step3.ROOT / req["input"]["audio_path"]
    if not audio.is_file():
        pytest.skip("audio personnel, absent du dépôt")
    if expected["error"] is None and not (step3.MODEL_DIR / "model_int8.onnx").is_file():
        pytest.skip("modèle non téléchargé")
    req["input"]["audio_path"] = str(audio)
    got = step3.run(req)
    assert got["transcription"]["text"] == expected["transcription"]["text"]
    assert (got["error"] or {}).get("code") == (expected["error"] or {}).get("code")
