"""Mode direct : le recollage des fenêtres ne perd, ne double et ne décale aucune trame."""
from types import SimpleNamespace

import numpy as np
import pytest

from pipeline.transcription.engine import Transcript
from pipeline.transcription.streaming import SPAN, STEP, LiveTranscriber, frame_count

RNG = np.random.default_rng(0)


class FakeModel:
    """Chaque trame ne dépend que de ses 25 ms de son : le résultat par fenêtres doit être exactement celui d'un seul calcul."""
    def __init__(self):
        self.lengths = []

    def run(self, _, inputs):
        x = inputs["audio"][0]
        self.lengths.append(len(x))
        frames = [x[i * STEP:i * STEP + SPAN] for i in range(frame_count(len(x)))]
        return [np.array([[f.mean(), f.std(), f[0]] for f in frames], np.float32)[None]]


def fake_engine():
    model = FakeModel()
    engine = SimpleNamespace(acoustic=SimpleNamespace(session=model), got=None, model=model)
    engine.decode = lambda logp: setattr(engine, "got", logp) or Transcript("ok")
    return engine


@pytest.mark.parametrize("seconds", [0.3, 1.0, 2.37, 6.0])
@pytest.mark.parametrize("left, right, hop", [(1.0, 0.3, 0.5), (1.5, 0.4, 0.75), (3.0, 0.5, 1.0)])
def test_every_frame_once_and_in_order(seconds, left, right, hop):
    # moyenne nulle et volume constant dans chaque bloc : la normalisation ne change pas en cours de route
    block = np.concatenate([a := RNG.normal(size=800), -a]).astype(np.float32)
    audio = np.tile(block, int(seconds * 10) + 1)[: int(seconds * 16_000) // 1600 * 1600]
    engine = fake_engine()
    live = LiveTranscriber(engine, left, right, hop)
    for i in range(0, len(audio), 1600):
        live.push(audio[i:i + 1600])
    live.finish()
    whole = fake_engine()
    once = LiveTranscriber(whole, hop=99)
    once.push(audio)
    once.finish()
    assert engine.got.shape == (frame_count(len(audio)), 3)
    np.testing.assert_allclose(engine.got, whole.got, atol=1e-3)


def test_last_computation_does_not_grow_with_the_sentence():
    last = {}
    for seconds in (5, 25):
        engine = fake_engine()
        live = LiveTranscriber(engine, 1.5, 0.4, 0.75)
        for _ in range(seconds * 10):
            live.push(RNG.normal(size=1600).astype(np.float32))
        live.finish()
        last[seconds] = engine.model.lengths[-1] / 16_000
        assert max(engine.model.lengths) / 16_000 < 1.5 + 0.4 + 0.75 + 0.2
    assert last[25] < 2.8


def test_end_right_after_a_computation():
    engine = fake_engine()
    live = LiveTranscriber(engine, 1.0, 0.3, 0.5)
    live.push(RNG.normal(size=16_000).astype(np.float32))
    live.finish()
    assert len(engine.got) == frame_count(16_000)


def test_default_is_one_full_computation_at_the_end():
    engine = fake_engine()
    live = LiveTranscriber(engine)
    for _ in range(50):
        assert live.push(RNG.normal(size=1600).astype(np.float32)) is False
    live.finish()
    assert engine.model.lengths == [50 * 1600]


@pytest.mark.parametrize("hop", [None, 0.5])
def test_person_starts_again_after_a_pause(hop):
    block = np.concatenate([a := RNG.normal(size=800), -a]).astype(np.float32)
    engine, whole = fake_engine(), fake_engine()
    live = LiveTranscriber(engine, 1.0, 0.3, hop)
    for i in range(30):
        live.push(block)
        if i in (9, 17):
            live.finish()  # fausse fin : le résultat est jeté
    live.finish()
    once = LiveTranscriber(whole)
    once.push(np.tile(block, 30))
    once.finish()
    np.testing.assert_allclose(engine.got, whole.got, atol=1e-3)
