"""Lancement isolé d'un module : lit l'objet de requête sur stdin, l'écrit sur stdout.

Exemple :
    python -m pipeline.intent < tests/intent/in_01.json > out.json
"""
from __future__ import annotations

import json
import sys
from typing import Callable


def run_module(run: Callable[[dict], dict]) -> None:
    raw = sys.stdin.read()
    if not raw.strip():
        sys.exit("Objet de requête JSON attendu sur l'entrée standard.")
    req = json.loads(raw)
    req = run(req)
    json.dump(req, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
