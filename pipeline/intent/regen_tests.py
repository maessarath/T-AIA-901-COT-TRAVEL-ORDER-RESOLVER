"""Régénère les sorties attendues des tests de l'étape 5 avec le classifieur actif.

À lancer après un changement de modèle ou de version, puis relire les différences avant de committer :
    python -m pipeline.intent.regen_tests
    git diff tests/intent
"""
from __future__ import annotations

import json

from pipeline.contract import ROOT
from pipeline.intent import run

TESTS_DIR = ROOT / "tests" / "intent"


def main() -> None:
    for in_file in sorted(TESTS_DIR.glob("in_*.json")):
        req = json.loads(in_file.read_text(encoding="utf-8"))
        out = run(req)
        out_file = TESTS_DIR / in_file.name.replace("in_", "out_")
        out_file.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        intent = out.get("intent") or {}
        error = (out.get("error") or {}).get("code", "")
        text = req["translation_en"]["text"] or "(texte vide)"
        print(f"{out_file.name}  is_trip={intent.get('is_trip')!s:<5} score={intent.get('score')!s:<5} {error:<15} {text}")


if __name__ == "__main__":
    main()
