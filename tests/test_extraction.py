"""Étape 6 · Départ et destination : paires d'exemples, contrat, repli et format de l'école."""
import json
from pathlib import Path

import pytest

import pipeline.extraction.module as module
from pipeline.extraction import run
from pipeline.extraction.batch import resolve_line
from pipeline.extraction.dataset import make_record
from pipeline.extraction.rules import RuleExtractor
from pipeline.extraction.transformer_ner import TransformerExtractor

PAIRS = Path(__file__).parent / "extraction"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _view(req: dict) -> dict:
    """Ce que le contrat fixe : le bloc places sans meta, le statut et l'erreur."""
    return {"places": {k: v for k, v in req["places"].items() if k != "meta"},
            "status": req["status"], "error": req["error"]}


@pytest.fixture(autouse=True)
def rules_backend(monkeypatch):
    monkeypatch.setenv("EXTRACTION_BACKEND", "rules")


@pytest.mark.parametrize("in_path", sorted(PAIRS.glob("in_*.json")), ids=lambda p: p.stem)
def test_pairs(in_path):
    out_path = in_path.with_name(in_path.name.replace("in_", "out_"))
    assert _view(run(_load(in_path))) == _view(_load(out_path))


def test_at_least_five_pairs_with_an_error_case():
    outs = [_load(p) for p in PAIRS.glob("out_*.json")]
    assert len(outs) >= 5
    assert any(o["error"] and o["error"]["code"] == "MISSING_PLACE" for o in outs)


def test_only_places_block_is_written():
    req = _load(PAIRS / "in_01.json")
    before = {k: v for k, v in req.items()}
    out = run(dict(req))
    assert set(out) - set(before) == {"places"}
    assert all(out[k] == v for k, v in before.items() if k not in ("status", "error"))


def test_never_raises(monkeypatch):
    class Broken:
        name = "broken"

        def extract(self, text):
            raise RuntimeError("boom")

    req = run({"translation_en": {"text": "from Cotonou to Parakou"}}, extractor=Broken())
    assert req["error"]["code"] == "INTERNAL_ERROR" and req["error"]["step"] == 6


def test_unavailable_backend_falls_back_to_rules(monkeypatch):
    monkeypatch.setattr(module, "_cache", {})
    monkeypatch.setattr(module, "_fallback_reason", {})
    monkeypatch.setattr(module, "load_extractor",
                        lambda name: RuleExtractor() if name == "rules" else (_ for _ in ()).throw(ImportError("no torch")))
    monkeypatch.setenv("EXTRACTION_BACKEND", "transformer")
    req = run({"translation_en": {"text": "I want to go from Cotonou to Parakou."}})
    assert req["places"]["departure"] == "Cotonou"
    assert req["places"]["meta"]["backend"] == "rules"
    assert "transformer unavailable" in req["places"]["meta"]["fallback"]


@pytest.mark.parametrize("text, dep, arr", [
    ("Je voudrais aller de Porto-Novo à Abomey demain matin.", "Porto-Novo", "Abomey"),
    ("Comment me rendre à Port-Boulet depuis Tours ?", "Tours", "Port-Boulet"),
    ("One ticket Cotonou Parakou please.", "Cotonou", "Parakou"),
    ("i want to go to dassa zoume from save", "save", "dassa zoume"),
])
def test_rules_examples(text, dep, arr):
    res = RuleExtractor().extract(text)
    assert (res["departure"], res["destination"]) == (dep, arr)


def test_batch_format_of_the_subject():
    extractor = RuleExtractor()
    assert resolve_line(extractor, "1,Je souhaite me rendre à Paris depuis Toulouse.") == "1,Toulouse,Paris"
    assert resolve_line(extractor, "2,Je veux aller de l'ordinateur au frigo.") == "2,UNKNOWN"
    assert resolve_line(extractor, "3,Hello, I want to go from Cotonou to Parakou") == "3,Cotonou,Parakou"
    assert resolve_line(extractor, "   ") is None


def test_inline_annotation_to_iob():
    rec = make_record("x", "From <Dep>Porto-Novo<EndDep> to <Arr>Comè<EndArr>.", "test")
    assert rec["text"] == "From Porto-Novo to Comè."
    assert rec["tags"] == ["O", "B-DEP", "I-DEP", "I-DEP", "O", "B-ARR", "O"]


def test_transformer_decoding_is_tolerant():
    text = "from Porto - Novo to Parakou"
    toks = [("from", 0, 4), ("Porto", 5, 10), ("-", 11, 12), ("Novo", 13, 17), ("to", 18, 20), ("Parakou", 21, 28)]
    tags = {0: ("O", .9), 1: ("I-DEP", .8), 2: ("I-DEP", .9), 3: ("I-DEP", .7), 4: ("O", .9), 5: ("B-ARR", .95)}
    res = TransformerExtractor._decode(text, toks, tags)
    assert (res["departure"], res["destination"]) == ("Porto - Novo", "Parakou")
    assert res["spans"][0]["confidence"] == 0.7


# ---------------------------------------------------------------- garanties sur les données et la mesure
from pipeline.extraction.batch import display_name
from pipeline.extraction.compare import mcnemar_exact
from pipeline.extraction.phrasing import EN, FR, split_lists


@pytest.mark.parametrize("table, seed", [(EN, 11), (FR, 12)], ids=["en", "fr"])
def test_test_phrasings_never_seen_in_training(table, seed):
    """Validation et test n'ont, en dehors des formules de base, que des formulations absentes de l'entraînement."""
    splits = split_lists(table, seed)
    for brick, parts in table.items():
        core = set(parts["core"])
        train = set(splits["train"][brick]) - core
        for other in ("dev", "test"):
            assert not (set(splits[other][brick]) - core) & train, (brick, other)
        assert not (set(splits["dev"][brick]) - core) & (set(splits["test"][brick]) - core), brick


def test_generated_sets_do_not_overlap(tmp_path):
    import subprocess
    import sys
    subprocess.run([sys.executable, "-m", "pipeline.extraction.generate", "--train", "400", "--test", "60",
                    "--out-dir", str(tmp_path)], check=True, capture_output=True)
    texts = {}
    for name in ("train", "dev", "test_generated", "test_unseen", "test_noisy", "test_fr"):
        lines = (tmp_path / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
        texts[name] = {json.loads(l)["text"] for l in lines}
    names = list(texts)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert not texts[a] & texts[b], (a, b)


def test_mcnemar():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(10, 10) == 1.0
    assert mcnemar_exact(20, 2) < 0.001


def test_display_name_for_the_subject_format():
    assert display_name("kotonou") == "Cotonou"
    assert display_name("port boulet") == "Port Boulet"


@pytest.mark.parametrize("text, dep, arr, via", [
    ("Je vais à Kétou mais en passant par Pobè et Sakété.", None, "Kétou", ["Pobè", "Sakété"]),
    ("Je pars de Cotonou pour Parakou en passant par Bohicon, Dassa-Zoumè et Savè.", "Cotonou", "Parakou",
     ["Bohicon", "Dassa-Zoumè", "Savè"]),
    ("I wan go Parakou, I dey Cotonou.", "Cotonou", "Parakou", []),
    ("Je suis sur Cotonou, je monte sur Parakou demain.", "Cotonou", "Parakou", []),
    ("I go Bohicon since Abomey.", "Abomey", "Bohicon", []),
])
def test_rules_benin_and_multiple_stops(text, dep, arr, via):
    res = RuleExtractor().extract(text)
    assert (res["departure"], res["destination"], res["via"]) == (dep, arr, via)


def test_postprocess_repairs_names():
    from pipeline.extraction.postprocess import repair
    from pipeline.extraction.text_utils import tokenize
    cases = [("Grand Popo from Ouidah", [(1, 1)], "Grand Popo"), ("to so-ava now", [(2, 3)], "so-ava"),
             ("à Parakou-là demain", [(1, 3)], "Parakou")]
    for text, spans, expected in cases:
        toks = tokenize(text)
        out = repair(text, toks, [{"label": "ARR", "start_tok": s, "end_tok": e, "probs": [0.9]} for s, e in spans])
        assert text[toks[out[0]["start_tok"]][1]:toks[out[0]["end_tok"]][2]] == expected
    toks = tokenize("Billet pour Allada")
    assert repair("Billet pour Allada", toks, [{"label": "DEP", "start_tok": 0, "end_tok": 0, "probs": [0.9]}]) == []


def test_dual_read_prefers_places_from_the_original_sentence():
    from pipeline.extraction.dual import DualReadExtractor

    class Fake:
        name = "fake"

        def extract(self, text):
            table = {"I want to go to savvy from Cotonou.": ("Cotonou", None, []),
                     "Je veux aller à Savè depuis Cotonou.": ("Cotonou", "Savè", [])}
            dep, arr, via = table[text]
            return {"departure": dep, "destination": arr, "via": via, "spans": []}

    res = DualReadExtractor(Fake()).extract("I want to go to savvy from Cotonou.", source="Je veux aller à Savè depuis Cotonou.")
    assert (res["departure"], res["destination"]) == ("Cotonou", "Savè")
    assert res["read_from"]["destination"] == "original"
    req = run({"language": {"code": "fra"}, "transcription": {"text": "Je veux aller à Savè depuis Cotonou."},
               "translation_en": {"text": "I want to go to savvy from Cotonou."}}, extractor=DualReadExtractor(Fake()))
    assert req["places"]["destination"] == "Savè" and not req.get("error")
