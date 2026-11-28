"""Étape 13 · Sortie (Franck).

Lit : ``language``, ``route``, ``answer``, ``speech``.
Écrit : ``output`` = {"displayed", "played"}.
Affiche la réponse dans le terminal et joue l'audio s'il existe.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import TextIO

_LABELS = {
    "fra": {"lang": "Langue détectée", "route": "Trajet trouvé", "km": "Distance : environ {km} km"},
    "eng": {"lang": "Detected language", "route": "Route found", "km": "Distance: about {km} km"},
}


def run(req: dict, play: bool = True, stream: TextIO | None = None) -> dict:
    out = stream or sys.stdout
    labels = _LABELS.get((req.get("answer") or {}).get("lang"), _LABELS["fra"])
    language = req.get("language") or {}
    answer = req.get("answer") or {}
    route = req.get("route")

    print(file=out)
    if language.get("name"):
        print(f"{labels['lang']} : {language['name']}", file=out)
        print(file=out)
    if route and not req.get("error"):
        print(f"{labels['route']} :", file=out)
        print("  " + " → ".join(route["path"]), file=out)
        print("  " + labels["km"].format(km=route["distance_km"]), file=out)
        print(file=out)
    if answer.get("text"):
        print(answer["text"], file=out)
    print(file=out)

    played = play and _play((req.get("speech") or {}).get("audio_path"))
    req["output"] = {"displayed": True, "played": played}
    return req


def _play(path: str | None) -> bool:
    if not path or not Path(path).is_file():
        return False
    for cmd in (["aplay", "-q", path], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path]):
        if shutil.which(cmd[0]):
            return subprocess.run(cmd, capture_output=True).returncode == 0
    return False
