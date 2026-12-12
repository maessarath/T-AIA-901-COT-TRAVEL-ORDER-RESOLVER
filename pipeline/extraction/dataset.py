"""Format des données d'extraction.

Annotation dans le texte (format du bootstrap) :
    I want to go from <Dep>Cotonou<EndDep> to <Arr>Parakou<EndArr> via <Via>Bohicon<EndVia>.

Chaque phrase devient un enregistrement JSONL :
    {"id", "text", "entities": [{"start", "end", "label", "text"}],
     "tokens": [...], "tags": ["O", "B-DEP", "I-DEP", ...], "source", "template"}
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .text_utils import tokenize

TAG_RE = re.compile(r"<(Dep|Arr|Via)>(.*?)<End\1>", re.IGNORECASE)
LABELS = {"dep": "DEP", "arr": "ARR", "via": "VIA"}


def parse_inline(annotated: str) -> tuple[str, list[dict]]:
    """Sépare le texte brut et les entités annotées."""
    text, entities, pos = [], [], 0
    length = 0
    for m in TAG_RE.finditer(annotated):
        before = annotated[pos:m.start()]
        text.append(before)
        length += len(before)
        value = m.group(2)
        entities.append({"start": length, "end": length + len(value),
                         "label": LABELS[m.group(1).lower()], "text": value})
        text.append(value)
        length += len(value)
        pos = m.end()
    text.append(annotated[pos:])
    plain = "".join(text)
    if "<" in plain and re.search(r"</?(dep|arr|via|end)", plain, re.IGNORECASE):
        raise ValueError(f"Balise mal formée : {annotated}")
    return plain, entities


def to_iob(text: str, entities: list[dict]) -> tuple[list[str], list[str]]:
    """Découpe en mots et donne à chacun son étiquette B-/I-/O."""
    tokens, tags = [], []
    for word, start, end in tokenize(text):
        tag = "O"
        for ent in entities:
            if ent["start"] <= start and end <= ent["end"]:
                tag = ("B-" if start == ent["start"] else "I-") + ent["label"]
                break
        tokens.append(word)
        tags.append(tag)
    return tokens, tags


def gold_slots(entities: list[dict]) -> dict:
    deps = [e["text"] for e in entities if e["label"] == "DEP"]
    arrs = [e["text"] for e in entities if e["label"] == "ARR"]
    return {
        "departure": deps[0] if deps else None,
        "destination": arrs[-1] if arrs else None,
        "via": [e["text"] for e in entities if e["label"] == "VIA"],
    }


def make_record(rid: str, annotated: str, source: str, template: str | None = None) -> dict:
    text, entities = parse_inline(annotated)
    tokens, tags = to_iob(text, entities)
    return {"id": rid, "text": text, "entities": entities, "tokens": tokens, "tags": tags,
            "source": source, "template": template}


def read_annotated_file(path: Path, prefix: str, source: str) -> list[dict]:
    """Lit un fichier texte : une phrase annotée par ligne, # pour les commentaires."""
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            records.append(make_record(f"{prefix}-{len(records) + 1:04d}", line, source))
    return records


def write_jsonl(path: Path, records: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
