"""Contract tests of step 12 (pipeline/speech/service.py), with a fake model: no torch, no download."""
from __future__ import annotations

import wave

import pytest

np = pytest.importorskip("numpy")

from pipeline.contract import ErrorCode, fail, new_request  # noqa: E402
from pipeline.speech import service  # noqa: E402
from pipeline.speech.config import ConfigError, load_inference_config  # noqa: E402
from pipeline.speech.engines import ModelNotFound, ModelRegistry, SpeechUnavailable  # noqa: E402

ENG_VOCAB = frozenset(" '-abcdefghijklmnopqrstuvwxyz")


class FakeSynthesizer:
    """0.1 s of tone per character, at the 22.05 kHz rate of the MMS models."""

    sample_rate = 22050

    def __init__(self, vocab=ENG_VOCAB):
        self.vocab = vocab
        self.calls: list[str] = []

    def synthesize(self, text: str) -> np.ndarray:
        self.calls.append(text)
        n = int(0.1 * self.sample_rate) * len(text)
        return (0.3 * np.sin(np.arange(n) * 0.05)).astype(np.float32)


@pytest.fixture
def out_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "OUT_DIR", tmp_path)
    return tmp_path


def registry_with(loader) -> ModelRegistry:
    return ModelRegistry(load_inference_config(), loader=loader)


def request(text: str | None, lang: str | None = "eng") -> dict:
    req = new_request({"type": "text", "source": "test", "text": "..."}, request_id="req-test")
    req["answer"] = {"text_en": text, "text": text, "lang": lang}
    return req


def test_answer_is_spoken_in_the_contract_format(out_dir):
    fake = FakeSynthesizer()
    req = service.run(request("Your route: Cotonou, Parakou (about 415 km)."), registry_with(lambda s: fake))

    assert req["status"] == "running" and req["error"] is None
    speech = req["speech"]
    assert speech["audio_path"] == str(out_dir / "req-test.wav")
    with wave.open(speech["audio_path"], "rb") as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
    assert speech["lang"] == "eng" and speech["sample_rate"] == 16000 and speech["duration_s"] > 0
    assert speech["meta"]["model"] == "facebook/mms-tts-eng"
    assert "four hundred and fifteen kilometres" in fake.calls[0]
    assert speech["meta"]["spoken_text"] == fake.calls[0]


def test_only_the_speech_block_is_written(out_dir):
    req = request("Hello.")
    before = {k: v for k, v in req.items()}
    service.run(req, registry_with(lambda s: FakeSynthesizer()))
    assert set(req) - set(before) == {"speech"}
    assert all(req[k] == before[k] for k in before)


def test_model_is_loaded_once(out_dir):
    loads = []
    registry = registry_with(lambda s: loads.append(s.lang) or FakeSynthesizer())
    for _ in range(3):
        service.run(request("Hello."), registry)
    assert loads == ["eng"]


def test_unconfigured_language_is_an_internal_error(out_dir):
    req = service.run(request("Bonjour", lang="yor"), registry_with(lambda s: FakeSynthesizer()))
    assert req["status"] == "error"
    assert req["error"]["code"] == ErrorCode.INTERNAL_ERROR.value and req["error"]["step"] == 12
    assert req["speech"]["audio_path"] is None and "yor" in req["speech"]["error"]


@pytest.mark.parametrize("text", ["", "   ", None, "!!! ???"])
def test_nothing_to_say_is_an_internal_error(out_dir, text):
    req = service.run(request(text), registry_with(lambda s: FakeSynthesizer()))
    assert req["error"]["code"] == ErrorCode.INTERNAL_ERROR.value
    assert req["speech"]["audio_path"] is None
    assert not list(out_dir.glob("*.wav"))


def test_missing_fine_tuned_model_is_reported(out_dir):
    def loader(settings):
        raise ModelNotFound(f"no VITS model in {settings.location}")

    req = service.run(request("a", lang="fon"), registry_with(loader))
    assert req["error"]["code"] == ErrorCode.INTERNAL_ERROR.value
    assert "ModelNotFound" in req["speech"]["error"]


def test_earlier_error_is_kept(out_dir):
    """The answer of a failed request is spoken; if speech fails too, the first error stays the one reported."""
    req = fail(request("I could not find a route.", lang="yor"), ErrorCode.NO_PATH, 10, "no path")
    service.run(req, registry_with(lambda s: FakeSynthesizer()))
    assert req["error"]["code"] == ErrorCode.NO_PATH.value
    assert req["speech"]["error"]


def test_missing_dependencies_skip_speech_without_failing(out_dir):
    def loader(settings):
        raise SpeechUnavailable("torch is not installed")

    req = service.run(request("Hello."), registry_with(loader))
    assert req["status"] == "running" and req["error"] is None
    assert req["speech"] == {"audio_path": None, "lang": "eng", "skipped": True, "reason": "torch is not installed"}


def test_synthesis_crash_does_not_raise(out_dir):
    class Broken(FakeSynthesizer):
        def synthesize(self, text):
            raise RuntimeError("CUDA out of memory")

    req = service.run(request("Hello."), registry_with(lambda s: Broken()))
    assert req["error"]["code"] == ErrorCode.INTERNAL_ERROR.value
    assert "CUDA out of memory" in req["error"]["message"]


def test_fon_numbers_are_reported_in_meta(out_dir):
    fon_vocab = frozenset(" '-_abcdefghijklmnopstuvwxyzáèéìíóúđěǎǐǒǔɔɖɛ́̌")
    req = service.run(request("Cotonou Parakou 415 km", lang="fon"), registry_with(lambda s: FakeSynthesizer(fon_vocab)))
    assert req["speech"]["meta"]["unverbalized_numbers"] == ["415"]
    assert "palakou" in req["speech"]["meta"]["spoken_text"]


# ------------------------------------------------------------------ configuration

def test_shipped_config_covers_the_supported_languages():
    from pipeline.contract import SUPPORTED_LANGS

    config = load_inference_config()
    assert set(SUPPORTED_LANGS) <= set(config.languages)
    fon = config.models["fon"]
    assert fon.engine == "vits" and fon.location.endswith("tts-fon-vits")
    assert not config.models["eng"].is_local


@pytest.mark.parametrize("body", [
    "",
    '[models.fon]\nnoise_scale = 0.5\n',                                  # no path nor hub_id
    '[models.fon]\npath = "a"\nhub_id = "b/c"\n',                          # both
    '[models.fon]\nhub_id = "b/c"\nspeaking_rate = 0\n',                   # invalid value
    '[models.fon]\nhub_id = "b/c"\nnoise_scale = "high"\n',                # wrong type
])
def test_invalid_config_is_rejected(tmp_path, body):
    path = tmp_path / "bad.toml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_inference_config(path)


# ------------------------------------------------------------------ engines

def test_every_fon_engine_is_configured_and_has_a_class(tmp_path):
    """Changing the single `engine = ...` line of the shipped file selects another configured model."""
    from pipeline.speech.config import DEFAULT_INFERENCE_CONFIG, ENGINES
    from pipeline.speech.engines import ENGINE_CLASSES

    assert set(ENGINE_CLASSES) == set(ENGINES)
    shipped = DEFAULT_INFERENCE_CONFIG.read_text(encoding="utf-8")
    for engine in ENGINES:
        path = tmp_path / f"{engine}.toml"
        path.write_text(shipped.replace('engine = "vits"', f'engine = "{engine}"', 1), encoding="utf-8")
        fon = load_inference_config(path).models["fon"]
        assert fon.engine == engine and engine in fon.location


def test_engine_specific_keys_are_kept_as_options(tmp_path):
    path = tmp_path / "one.toml"
    path.write_text('[models.fon]\nengine = "f5"\n[models.fon.f5]\nhub_id = "a/b"\nsteps = 16\nseed = 3\n', encoding="utf-8")
    fon = load_inference_config(path).models["fon"]
    assert (fon.engine, fon.location, fon.is_local, fon.seed) == ("f5", "a/b", False, 3)
    assert fon.option("steps") == 16 and fon.option("missing", 7) == 7


@pytest.mark.parametrize("body", [
    '[models.fon]\nengine = "tacotron"\nhub_id = "a/b"\n',                 # unknown engine
    '[models.fon]\nengine = "spark"\n[models.fon.vits]\nhub_id = "a/b"\n',  # chosen engine has no table
])
def test_invalid_engine_is_rejected(tmp_path, body):
    path = tmp_path / "bad.toml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_inference_config(path)


def test_missing_weights_are_reported_by_name(tmp_path):
    from pipeline.speech.config import ModelSettings
    from pipeline.speech.engines.hub import model_dir

    settings = ModelSettings(lang="fon", location=str(tmp_path), is_local=True, engine="speecht5")
    with pytest.raises(ModelNotFound, match="vocab.json"):
        model_dir(settings, "vocab.json")


def test_each_engine_prepares_the_text_its_own_way(out_dir):
    """Models trained on fon letters respell French words; the others keep them. The service asks the engine."""
    pytest.importorskip("num2words")
    from pipeline.speech.engines.base import BaseSynthesizer

    class Keeps(FakeSynthesizer, BaseSynthesizer):
        french, vocab = "keep", None

        def __init__(self):
            self.calls = []

    fake = Keeps()
    req = service.run(request("Cotonou, Parakou (415 km).", lang="fon"), registry_with(lambda s: fake))
    assert fake.calls == ["cotonou, parakou (quatre cent quinze kilomètres)."]
    assert req["speech"]["meta"]["rewritten_words"] == [["415", "quatre cent quinze"]]
    assert req["speech"]["meta"]["unverbalized_numbers"] == []
