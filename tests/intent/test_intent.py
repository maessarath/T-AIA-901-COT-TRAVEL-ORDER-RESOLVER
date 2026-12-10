"""Étape 5 : rejoue les paires tests/intent/in_XX.json -> out_XX.json."""
import json
from pathlib import Path

import pytest

from pipeline.intent import run

HERE = Path(__file__).parent
CASES = sorted(HERE.glob("in_*.json"))


@pytest.mark.parametrize("in_file", CASES, ids=lambda p: p.stem)
def test_example_pair(in_file):
    req = json.loads(in_file.read_text(encoding="utf-8"))
    expected = json.loads((HERE / in_file.name.replace("in_", "out_")).read_text(encoding="utf-8"))
    assert run(req) == expected


def test_at_least_five_pairs_with_an_error_case():
    outs = [json.loads((HERE / p.name.replace("in_", "out_")).read_text(encoding="utf-8")) for p in CASES]
    assert len(outs) >= 5
    assert any(o["status"] == "error" for o in outs)


def test_only_intent_block_is_written():
    req = json.loads(CASES[0].read_text(encoding="utf-8"))
    before = {k: v for k, v in req.items() if k not in ("intent", "status", "error")}
    out = run(json.loads(CASES[0].read_text(encoding="utf-8")))
    assert {k: v for k, v in out.items() if k not in ("intent", "status", "error")} == before
