"""Tests de comportement (méthode CheckList, Ribeiro et al., ACL 2020) : au-delà du score moyen.

    python -m pipeline.extraction.checklist --backends rules spacy transformer

À partir de phrases de base annotées (test_manual, test_hard, test_real_fr), chaque transformation produit une
nouvelle phrase dont on connaît la réponse attendue :

    INV  invariance : la réponse ne doit pas changer (minuscules, accents, ponctuation, politesse, moment,
         prénom, faute hors des lieux, espace en trop)
    DIR  direction : la réponse doit changer d'une façon connue (on échange les deux lieux dans la phrase :
         départ et destination doivent s'échanger)
    MFT  capacité : des lieux inventés (« Tekpanu », « Ilomba ») à la place des vrais : seul le contexte permet
         de les trouver ; et des phrases sans lieu, où rien ne doit être rendu

Résultat : taux d'échec par test et par modèle, dans docs/extraction/results/checklist.json et checklist.md.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import unicodedata
import zlib
from pathlib import Path

from .dataset import gold_slots, make_record, read_jsonl
from .module import load_extractor
from .text_utils import fold

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "extraction"
RESULTS_DIR = ROOT / "docs" / "extraction" / "results"
BASE_SETS = ("test_manual", "test_hard", "test_real_fr")
# Noms inventés, qui ne figurent dans aucune liste ni dans aucune donnée d'entraînement.
INVENTED = ["Tekpanu", "Ilomba", "Gbevoli", "Assinkro", "Kourdami", "Zalimbé", "Ouanzo", "Hétonvi", "Dabakpé",
            "Sorikanda", "Mélintou", "Yovokan", "Akrèdji", "Bonsalé", "Tchiroukou", "Lagbéto"]
PEOPLE = {"Albert": "Florent", "Nikki": "Rachida", "Grace": "Esther", "Paul": "Jonas", "Sena": "Mawuli"}
NO_PLACE = ["I want to go from the bank to the bakery.", "Take me from the garage to the church, please.",
            "How do I get from the hotel to the beach?", "Je veux aller de la banque à la boulangerie.",
            "Emmène-moi du garage à l'église.", "Comment aller de l'hôtel à la plage ?",
            "I need to go to the doctor tomorrow.", "Je dois aller au marché demain matin."]


def _is_fr(text: str) -> bool:
    t = f" {text.lower()} "
    return sum(w in t for w in (" je ", " de ", " à ", " vers ", " pour ", " aller ", " depuis ")) >= 2


def _strip_accents(text: str) -> str:
    return unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFKD", text)
                                                if not unicodedata.combining(c)))


def _rebuild(rec: dict, new_places: dict[int, str] | None = None, text_fn=None) -> tuple[str, dict]:
    """Réécrit la phrase : remplace des lieux (par indice d'entité) et/ou transforme le texte hors des lieux."""
    text, pieces, pos = rec["text"], [], 0
    for i, ent in enumerate(sorted(rec["entities"], key=lambda e: e["start"])):
        before = text[pos:ent["start"]]
        pieces.append(text_fn(before) if text_fn else before)
        value = (new_places or {}).get(i, ent["text"])
        tag = ent["label"].capitalize()
        pieces.append(f"<{tag}>{value}<End{tag}>")
        pos = ent["end"]
    rest = text[pos:]
    pieces.append(text_fn(rest) if text_fn else rest)
    annotated = "".join(pieces)
    new = make_record(rec["id"], annotated, "checklist")
    return new["text"], gold_slots(new["entities"])


def _typo_outside(text: str, rng: random.Random) -> str:
    words = [m for m in re.finditer(r"[A-Za-zÀ-ÿ]{5,}", text)]
    if not words:
        return text
    m = rng.choice(words)
    w = m.group(0)
    i = rng.randrange(1, len(w) - 2)
    return text[:m.start()] + w[:i] + w[i + 1] + w[i] + w[i + 2:] + text[m.end():]


def build_cases(seed: int = 0) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    base = [r for s in BASE_SETS if (DATA_DIR / f"{s}.jsonl").is_file() for r in read_jsonl(DATA_DIR / f"{s}.jsonl")]
    with_places = [r for r in base if r["entities"]]
    cases: dict[str, list[dict]] = {}

    def add(name, kind, text, gold, origin):
        cases.setdefault(name, []).append({"kind": kind, "text": text, "gold": gold, "origin": origin})

    for rec in with_places:
        fr = _is_fr(rec["text"])
        add("INV minuscules", "INV", *_rebuild(rec, text_fn=str.lower), rec["text"])
        add("INV sans accents", "INV", *_rebuild(rec, text_fn=_strip_accents), rec["text"])
        add("INV sans ponctuation", "INV", *_rebuild(rec, text_fn=lambda t: re.sub(r"[.,!?;:]", "", t)), rec["text"])
        t, g = _rebuild(rec)
        add("INV politesse au début", "INV", ("Bonjour, " if fr else "Hello, ") + t[:1].lower() + t[1:], g, rec["text"])
        add("INV moment à la fin", "INV", t.rstrip(".?! ") + (" demain matin." if fr else " tomorrow morning."), g, rec["text"])
        swapped = t
        for old, new in PEOPLE.items():
            swapped = re.sub(rf"\b{old}\b(?!<)", new, swapped)
        if swapped != t and all(fold(v) in fold(swapped) for v in (g["departure"], g["destination"]) if v):
            add("INV autre prénom", "INV", swapped, g, rec["text"])
        add("INV faute hors des lieux", "INV", *_rebuild(rec, text_fn=lambda s: _typo_outside(s, rng)), rec["text"])
        # DIR : échanger départ et destination dans le texte
        idx = {e["label"]: i for i, e in enumerate(sorted(rec["entities"], key=lambda e: e["start"]))
               if e["label"] in ("DEP", "ARR")}
        ents = sorted(rec["entities"], key=lambda e: e["start"])
        if "DEP" in idx and "ARR" in idx:
            text2, _ = _rebuild(rec, {idx["DEP"]: ents[idx["ARR"]]["text"], idx["ARR"]: ents[idx["DEP"]]["text"]})
            gold2 = dict(g, departure=g["destination"], destination=g["departure"])
            add("DIR lieux échangés", "DIR", text2, gold2, rec["text"])
        # MFT : lieux inventés
        start = zlib.crc32(rec["id"].encode())  # stable d'une exécution à l'autre, contrairement à hash()
        new = {i: INVENTED[(start + i) % len(INVENTED)] for i in range(len(ents))}
        add("MFT lieux inventés", "MFT", *_rebuild(rec, new), rec["text"])
    for t in NO_PLACE:
        add("MFT aucun lieu", "MFT", t, {"departure": None, "destination": None, "via": []}, t)
    return cases


def _key(pred: dict) -> tuple:
    return tuple(fold(pred[k]) if pred[k] else None for k in ("departure", "destination"))


def run_cases(extractor, cases: dict[str, list[dict]]) -> dict:
    """Deux mesures par test : échec par rapport à la bonne réponse, et changement d'avis par rapport à la
    réponse du même modèle sur la phrase d'origine (le vrai test d'invariance, qui isole l'effet de la transformation)."""
    cache: dict[str, tuple] = {}

    def predict(text: str) -> tuple:
        if text not in cache:
            cache[text] = _key(extractor.extract(text))
        return cache[text]

    out = {}
    for name, items in cases.items():
        fails, flips = [], 0
        for c in items:
            got, want = predict(c["text"]), _key(c["gold"])
            before = predict(c["origin"])
            if c["kind"] == "INV":
                flips += got != before
            elif c["kind"] == "DIR":
                flips += got != (before[1], before[0])
            if got != want:
                fails.append({"text": c["text"], "gold": dict(zip(("departure", "destination"), want)),
                              "pred": dict(zip(("departure", "destination"), got))})
        out[name] = {"n": len(items), "failures": len(fails), "failure_rate": round(len(fails) / len(items), 4),
                     "flip_rate": round(flips / len(items), 4) if items[0]["kind"] != "MFT" else None,
                     "examples": fails[:5]}
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--backends", nargs="+", default=["rules"])
    args = parser.parse_args()
    cases = build_cases()
    report = {}
    for backend in args.backends:
        report[backend] = run_cases(load_extractor(backend), cases)
        print(f"{backend} terminé", flush=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "checklist.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    names = list(cases)
    def cell(r: dict) -> str:
        flip = f" ({100 * r['flip_rate']:.0f} %)" if r["flip_rate"] is not None else ""
        return f"{100 * r['failure_rate']:.0f} %{flip}"

    lines = ["| Test | n | " + " | ".join(args.backends) + " |", "|---|---|" + "---|" * len(args.backends)]
    for name in names:
        lines.append(f"| {name} | {len(cases[name])} | " + " | ".join(cell(report[b][name]) for b in args.backends) + " |")
    table = ("Taux d'échec par rapport à la bonne réponse, et entre parenthèses taux de changement d'avis par rapport "
             "à la phrase d'origine (le vrai test d'invariance). Plus bas = mieux.\n\n" + "\n".join(lines) + "\n")
    (RESULTS_DIR / "checklist.md").write_text(table, encoding="utf-8")
    print(table)


if __name__ == "__main__":
    main()
