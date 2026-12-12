"""Construit test_translated.jsonl : le vrai chemin du pipeline, français → anglais (étape 4) → extraction (étape 6).

    python -m pipeline.extraction.translate_test [--model facebook/nllb-200-distilled-600M] [--n-fr 120]

Phrases sources : test_real_fr (Dara), les phrases françaises de test_hard et un échantillon de test_fr.
Elles sont traduites par le modèle de traduction de l'équipe (NLLB-200, choix de David), puis le départ et la
destination attendus sont repris de l'annotation française. On mesure deux choses :
    - si le nom du lieu survit à la traduction (rapport écrit dans docs/extraction/results/translation_check.json) ;
    - ce que l'extraction trouve dans la phrase anglaise (via evaluate.py, jeu test_translated).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

from .dataset import gold_slots, read_jsonl, write_jsonl
from .text_utils import fold

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "extraction"
RESULTS_DIR = ROOT / "docs" / "extraction" / "results"
FRENCH_HINTS = (" je ", " de ", " à ", " vers ", " pour ", "comment", " depuis ", "aller", " mon ", " ma ")


def _is_french(text: str) -> bool:
    t = f" {text.lower()} "
    return sum(h in t for h in FRENCH_HINTS) >= 2


def sources(n_fr: int, seed: int) -> list[dict]:
    recs = read_jsonl(DATA_DIR / "test_real_fr.jsonl")
    recs += [r for r in read_jsonl(DATA_DIR / "test_hard.jsonl") if _is_french(r["text"])]
    fr = read_jsonl(DATA_DIR / "test_fr.jsonl")
    recs += random.Random(seed).sample(fr, min(n_fr, len(fr)))
    return recs


def translate(texts: list[str], model_name: str, batch: int = 8) -> list[str]:
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(model_name, src_lang="fra_Latn")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForSeq2SeqLM.from_pretrained(model_name).eval().to(device)
    out = []
    for i in range(0, len(texts), batch):
        enc = tok(texts[i:i + batch], return_tensors="pt", padding=True, truncation=True, max_length=128).to(device)
        with torch.inference_mode():
            gen = model.generate(**enc, forced_bos_token_id=tok.convert_tokens_to_ids("eng_Latn"),
                                 max_new_tokens=96, num_beams=4)
        out += tok.batch_decode(gen, skip_special_tokens=True)
        print(f"  {len(out)}/{len(texts)} phrases traduites", flush=True)
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default="facebook/nllb-200-distilled-600M")
    parser.add_argument("--n-fr", type=int, default=120)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    recs = sources(args.n_fr, args.seed)
    t0 = time.perf_counter()
    english = translate([r["text"] for r in recs], args.model)
    seconds = time.perf_counter() - t0

    out, kept, total, lost = [], 0, 0, []
    for rec, en in zip(recs, english):
        gold = gold_slots(rec["entities"])
        for slot in ("departure", "destination"):
            if gold[slot]:
                total += 1
                if fold(gold[slot]) in fold(en):
                    kept += 1
                else:
                    lost.append({"fr": rec["text"], "en": en, "place": gold[slot]})
        out.append({"id": f"tr-{rec['id']}", "text": en, "source_text": rec["text"], "entities": [],
                    "gold": gold, "source": "nllb", "template": rec.get("template")})
    write_jsonl(DATA_DIR / "test_translated.jsonl", out)
    report = {"model": args.model, "sentences": len(out), "places": total, "places_kept": kept,
              "kept_rate": round(kept / total, 4) if total else None, "seconds_per_sentence": round(seconds / len(out), 2),
              "lost": lost}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "translation_check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                        encoding="utf-8")
    print(f"{len(out)} phrases ; lieux conservés par la traduction : {kept}/{total} ; "
          f"{seconds / len(out):.2f} s par phrase")
    for item in lost[:15]:
        print(f"  PERDU « {item['place']} » : {item['fr']}  →  {item['en']}")


if __name__ == "__main__":
    main()
