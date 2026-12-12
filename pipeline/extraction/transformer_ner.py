"""Modèle 3 : Transformer fine-tuné en classification de mots (étiquettes IOB DEP / ARR / VIA).

Modèle de base : mDeBERTa-v3 (multilingue : lit l'anglais du pipeline, le français de l'évaluation de l'école et les
noms de lieux fongbe), préféré à XLM-RoBERTa au réglage : F1 de validation 0,996 contre 0,989. Chaque mot reçoit une étiquette O, B-DEP, I-DEP, B-ARR, I-ARR,
B-VIA ou I-VIA ; seule la première sous-unité d'un mot est étiquetée.

Entraînement (GPU conseillé : 6 min sur un T4 ; notebooks/extraction/colab_benchmark.ipynb) :
    python -m pipeline.extraction.transformer_ner --no-freeze
Le modèle est écrit dans models/extraction/transformer/ (non versionné, voir .gitignore).
La mesure « avant fine-tuning » est l'époque 0 de docs/extraction/results/transformer_training.json.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
import unicodedata
from pathlib import Path

from .dataset import gold_slots, read_jsonl
from .text_utils import tokenize

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "extraction"
# Dossier du modèle entraîné ; EXTRACTION_TRANSFORMER_DIR permet de le placer ailleurs (modèle partagé, autre disque).
MODEL_DIR = Path(os.environ.get("EXTRACTION_TRANSFORMER_DIR") or ROOT / "models" / "extraction" / "transformer")
RESULTS_DIR = ROOT / "docs" / "extraction" / "results"
BASE_MODEL = "microsoft/mdeberta-v3-base"  # meilleure configuration du réglage (docs/extraction/colab_sweep.csv)
TAGS = ["O", "B-DEP", "I-DEP", "B-ARR", "I-ARR", "B-VIA", "I-VIA"]
MAX_LEN = 256  # sous-unités ; une demande dépasse rarement 60


class TransformerExtractor:
    name = "transformer"

    def __init__(self, model_dir: Path = MODEL_DIR, model=None, tokenizer=None, quantize: bool = False,
                 repair: bool = True):
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer

        if model is None:
            if not (model_dir / "config.json").is_file():
                raise FileNotFoundError(f"Transformer model not trained: {model_dir} "
                                        "(python -m pipeline.extraction.transformer_ner)")
            tokenizer = AutoTokenizer.from_pretrained(model_dir)
            model = AutoModelForTokenClassification.from_pretrained(model_dir)
        if quantize:
            # Couches linéaires en entiers 8 bits : moins de mémoire et plus rapide sur CPU, pour une perte à mesurer.
            model = torch.quantization.quantize_dynamic(model.eval(), {torch.nn.Linear}, dtype=torch.qint8)
            self.name = "transformer_int8"
        if not repair:
            self.name = self.name + "_raw"
        self.repair = repair
        self.torch, self.model, self.tokenizer = torch, model.eval(), tokenizer
        self.id2tag = {i: t for i, t in enumerate(TAGS)}

    def extract(self, text: str) -> dict:
        text = unicodedata.normalize("NFC", text)
        toks = tokenize(text)
        if not toks:
            return {"departure": None, "destination": None, "via": [], "spans": []}
        enc = self.tokenizer([w for w, _, _ in toks], is_split_into_words=True, truncation=True,
                             max_length=MAX_LEN, return_tensors="pt")
        with self.torch.inference_mode():
            inputs = {k: v.to(self.model.device) for k, v in enc.items()}
            probs = self.model(**inputs).logits[0].softmax(-1).cpu()
        word_tag: dict[int, tuple[str, float]] = {}
        for pos, wid in enumerate(enc.word_ids(0)):
            if wid is not None and wid not in word_tag:
                p, idx = probs[pos].max(-1)
                word_tag[wid] = (self.id2tag[int(idx)], float(p))
        from .postprocess import repair
        return self._decode(text, toks, word_tag, repair if self.repair else None)

    @staticmethod
    def _decode(text: str, toks, word_tag, fix=None) -> dict:
        """Regroupe les mots étiquetés en lieux. Un I- sans B- devant ouvre un lieu (lecture tolérante)."""
        ents, cur = [], None
        for i in range(len(toks)):
            tag, prob = word_tag.get(i, ("O", 1.0))
            kind = tag[2:] if tag != "O" else None
            if kind and cur and cur["label"] == kind and tag.startswith("I-"):
                cur["end_tok"], cur["probs"] = i, cur["probs"] + [prob]
                continue
            if cur:
                ents.append(cur)
                cur = None
            if kind:
                cur = {"label": kind, "start_tok": i, "end_tok": i, "probs": [prob]}
        if cur:
            ents.append(cur)
        if fix:
            ents = fix(text, toks, ents)  # corrections après coup (postprocess.py)
        spans = []
        for e in ents:
            start, end = toks[e["start_tok"]][1], toks[e["end_tok"]][2]
            spans.append({"text": text[start:end], "start": start, "end": end, "label": e["label"],
                          "confidence": round(min(e["probs"]), 4)})
        slots = gold_slots(spans)
        slots["spans"] = spans
        return slots


# ---------------------------------------------------------------------------- entraînement
def _encode(tokenizer, records: list[dict]) -> list[dict]:
    tag2id = {t: i for i, t in enumerate(TAGS)}
    feats = []
    for rec in records:
        enc = tokenizer(rec["tokens"], is_split_into_words=True, truncation=True, max_length=MAX_LEN)
        labels, prev = [], None
        for wid in enc.word_ids():
            labels.append(-100 if wid is None or wid == prev else tag2id[rec["tags"][wid]])
            prev = wid
        feats.append({"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"], "labels": labels})
    return feats


def train(base_model: str, epochs: int, batch_size: int, lr: float, seed: int, out_dir: Path = MODEL_DIR,
          tag: str = "transformer", freeze_embeddings: bool = True, save: bool = True,
          data_dir: Path = DATA_DIR) -> dict:
    import torch
    from torch.utils.data import DataLoader
    from transformers import (AutoModelForTokenClassification, AutoTokenizer, DataCollatorForTokenClassification,
                              get_linear_schedule_with_warmup)
    from .evaluate import evaluate

    random.seed(seed)
    torch.manual_seed(seed)
    train_recs = read_jsonl(data_dir / "train.jsonl")
    dev_recs = read_jsonl(data_dir / "dev.jsonl")
    tokenizer = AutoTokenizer.from_pretrained(base_model)
    model = AutoModelForTokenClassification.from_pretrained(
        base_model, num_labels=len(TAGS), id2label=dict(enumerate(TAGS)), label2id={t: i for i, t in enumerate(TAGS)})
    # Le vocabulaire (250 000 sous-unités) reste figé : 3 fois moins de mémoire, sans perte mesurable sur ce problème.
    # Transformers 5 charge un modèle dans le format de son fichier : mDeBERTa est publié en 16 bits, et l'entraîner
    # ainsi sans mise à l'échelle donne une perte « nan ». On entraîne toujours en 32 bits.
    model.float()
    if freeze_embeddings:
        model.get_input_embeddings().requires_grad_(False)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())

    loader = DataLoader(_encode(tokenizer, train_recs), batch_size=batch_size, shuffle=True,
                        collate_fn=DataCollatorForTokenClassification(tokenizer))
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr, weight_decay=0.01)
    steps = epochs * len(loader)
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * steps), steps)
    extractor = TransformerExtractor(model=model, tokenizer=tokenizer)

    def dev_score() -> dict:
        model.eval()
        res = evaluate(extractor, dev_recs)
        return {"dev_f1": res["micro_dep_arr"]["f1"], "dev_sentence_accuracy": res["sentence_accuracy"]}

    print(f"{base_model} : {total / 1e6:.0f} M paramètres, {trainable / 1e6:.0f} M entraînés ; "
          f"{len(train_recs)} phrases, {len(loader)} lots par époque", flush=True)
    history = [{"epoch": 0, "loss": None, **dev_score()}]
    print(f"époque 0  dev F1 = {history[0]['dev_f1']:.4f}  (avant fine-tuning)", flush=True)
    best, t0 = -1.0, time.perf_counter()
    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        for step, batch in enumerate(loader, 1):
            loss = model(**{k: v.to(device) for k, v in batch.items()}).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()
            total_loss += loss.item()
            if step % 25 == 0:
                print(f"  époque {epoch} lot {step}/{len(loader)} perte {total_loss / step:.4f} "
                      f"({time.perf_counter() - t0:.0f} s)", flush=True)
        score = dev_score()
        history.append({"epoch": epoch, "loss": round(total_loss / len(loader), 4), **score})
        print(f"époque {epoch}  perte = {total_loss / len(loader):.4f}  dev F1 = {score['dev_f1']:.4f}", flush=True)
        if score["dev_f1"] > best:
            # meilleure époque gardée en mémoire : une seule écriture sur disque, à la fin
            best, best_epoch = score["dev_f1"], epoch
            best_state = {k: v.detach().to("cpu", copy=True) for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    if save:
        out_dir.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(out_dir)
        tokenizer.save_pretrained(out_dir)
    report = {"base_model": base_model, "epochs": epochs, "batch_size": batch_size, "lr": lr, "seed": seed,
              "max_len": MAX_LEN, "frozen": "input embeddings" if freeze_embeddings else None, "params_total": total, "params_trained": trainable,
              "train_size": len(train_recs), "dev_size": len(dev_recs), "best_dev_f1": best, "best_epoch": best_epoch,
              "train_seconds": round(time.perf_counter() - t0, 1), "device": device, "history": history}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"{tag}_training.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Meilleur dev F1 = {best:.4f} (époque {best_epoch})" + (f", modèle écrit dans {out_dir}" if save else ""))
    return report


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Fine-tune le Transformer de l'étape 6.")
    parser.add_argument("--base-model", default=BASE_MODEL)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=8e-5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=MODEL_DIR)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR, help="dossier de train.jsonl et dev.jsonl")
    parser.add_argument("--tag", default="transformer", help="préfixe du rapport docs/extraction/results/<tag>_training.json")
    parser.add_argument("--no-freeze", action="store_true", help="entraîne aussi le vocabulaire (GPU conseillé)")
    args = parser.parse_args()
    train(args.base_model, args.epochs, args.batch_size, args.lr, args.seed, args.out_dir, args.tag, not args.no_freeze,
          data_dir=args.data_dir)


if __name__ == "__main__":
    main()
