"""Modèle 2 : reconnaissance d'entités spaCy (étiquettes DEP, ARR, VIA).

Deux extracteurs, pour mesurer l'effet du fine-tuning sur le même modèle de base :
    spacy_pretrained  en_core_web_sm tel quel : il repère les lieux (GPE, LOC, FAC), puis les
                      indices de la base de règles leur donnent un rôle. AVANT fine-tuning.
    spacy             en_core_web_sm dont le composant NER est ré-entraîné sur nos phrases
                      pour sortir directement DEP / ARR / VIA. APRÈS fine-tuning.

Entraînement (CPU, quelques minutes) :
    python -m pipeline.extraction.spacy_ner --epochs 20
Le modèle est écrit dans models/extraction/spacy/ (non versionné, voir .gitignore).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

from .dataset import gold_slots, read_jsonl
from .rules import Candidate, RuleExtractor
from .text_utils import tokenize

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "extraction"
# Dossier du modèle entraîné ; EXTRACTION_SPACY_DIR permet de le placer ailleurs (modèle partagé, autre disque).
MODEL_DIR = Path(os.environ.get("EXTRACTION_SPACY_DIR") or ROOT / "models" / "extraction" / "spacy")
RESULTS_DIR = ROOT / "docs" / "extraction" / "results"
BASE_MODEL = "en_core_web_sm"
LABELS = ("DEP", "ARR", "VIA")
PLACE_LABELS = {"GPE", "LOC", "FAC"}


def _slots(text: str, entities: list[dict]) -> dict:
    slots = gold_slots(entities)
    slots["spans"] = entities
    return slots


class SpacyExtractor:
    """Après fine-tuning : le modèle sort directement les rôles."""
    name = "spacy"

    def __init__(self, model_dir: Path = MODEL_DIR, nlp=None):
        import spacy
        if nlp is None and not (model_dir / "meta.json").is_file():
            raise FileNotFoundError(f"spaCy model not trained: {model_dir} "
                                    "(python -m pipeline.extraction.spacy_ner)")
        self.nlp = nlp or spacy.load(model_dir)

    def extract(self, text: str) -> dict:
        doc = self.nlp(text)
        ents = [{"text": e.text, "start": e.start_char, "end": e.end_char, "label": e.label_}
                for e in doc.ents if e.label_ in LABELS]
        return _slots(text, ents)


class PretrainedSpacyExtractor:
    """Avant fine-tuning : lieux trouvés par le NER générique, rôles donnés par les indices des règles."""
    name = "spacy_pretrained"

    def __init__(self):
        import spacy
        self.nlp = spacy.load(BASE_MODEL, exclude=["parser", "lemmatizer"])
        self.rules = RuleExtractor()

    def extract(self, text: str) -> dict:
        toks = tokenize(text)
        kept, prev_end = [], 0
        for ent in self.nlp(text).ents:
            if ent.label_ not in PLACE_LABELS:
                continue
            idx = [i for i, (_, s, e) in enumerate(toks) if s >= ent.start_char and e <= ent.end_char]
            if not idx:
                continue
            cand = Candidate(idx[0], idx[-1] + 1, ent.text, ent.start_char, ent.end_char, "known")
            cand.role, cand.cue = self.rules._role(toks, prev_end, cand.start_tok)
            kept.append(cand)
            prev_end = cand.end_tok
        return self.rules._assign(kept)


# ---------------------------------------------------------------------------- entraînement
def _examples(nlp, records: list[dict]):
    from spacy.training import Example
    examples, skipped = [], 0
    for rec in records:
        doc = nlp.make_doc(rec["text"])
        spans = []
        for ent in rec["entities"]:
            span = doc.char_span(ent["start"], ent["end"], label=ent["label"], alignment_mode="expand")
            if span is None:
                skipped += 1
                continue
            spans.append((span.start_char, span.end_char, ent["label"]))
        examples.append(Example.from_dict(doc, {"entities": spans}))
    return examples, skipped


def _dev_f1(extractor, records: list[dict]) -> float:
    from .evaluate import evaluate
    return evaluate(extractor, records)["micro_dep_arr"]["f1"]


def train(epochs: int, seed: int, dropout: float) -> dict:
    import spacy
    from spacy.util import compounding, minibatch

    random.seed(seed)
    spacy.util.fix_random_seed(seed)
    train_recs = read_jsonl(DATA_DIR / "train.jsonl")
    dev_recs = read_jsonl(DATA_DIR / "dev.jsonl")

    # Base : en_core_web_sm. Son composant NER a son propre tok2vec : on ne garde que lui.
    nlp = spacy.load(BASE_MODEL, exclude=["tagger", "parser", "attribute_ruler", "lemmatizer", "senter"])
    ner = nlp.get_pipe("ner")
    for label in LABELS:
        ner.add_label(label)
    examples, skipped = _examples(nlp, train_recs)
    print(f"{len(examples)} phrases d'entraînement, {skipped} entités non alignées ignorées")

    extractor = SpacyExtractor(nlp=nlp)
    history = [{"epoch": 0, "loss": None, "dev_f1": _dev_f1(extractor, dev_recs)}]
    print(f"époque  0  dev F1 = {history[0]['dev_f1']:.4f}  (avant entraînement)")
    best, t0 = -1.0, time.perf_counter()
    with nlp.select_pipes(enable=["ner"]):
        optimizer = nlp.resume_training()
        for epoch in range(1, epochs + 1):
            random.shuffle(examples)
            losses: dict = {}
            for batch in minibatch(examples, size=compounding(4.0, 32.0, 1.001)):
                nlp.update(batch, drop=dropout, sgd=optimizer, losses=losses)
            f1 = _dev_f1(extractor, dev_recs)
            history.append({"epoch": epoch, "loss": round(losses["ner"], 2), "dev_f1": f1})
            print(f"époque {epoch:2d}  perte = {losses['ner']:8.2f}  dev F1 = {f1:.4f}", flush=True)
            if f1 > best:
                best = f1
                MODEL_DIR.mkdir(parents=True, exist_ok=True)
                nlp.to_disk(MODEL_DIR)
    report = {"base_model": BASE_MODEL, "epochs": epochs, "dropout": dropout, "seed": seed,
              "train_size": len(examples), "dev_size": len(dev_recs), "best_dev_f1": best,
              "train_seconds": round(time.perf_counter() - t0, 1), "history": history}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "spacy_training.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Meilleur dev F1 = {best:.4f}, modèle écrit dans {MODEL_DIR}")
    return report


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Entraîne le modèle spaCy de l'étape 6.")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--dropout", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    train(args.epochs, args.seed, args.dropout)


if __name__ == "__main__":
    main()
