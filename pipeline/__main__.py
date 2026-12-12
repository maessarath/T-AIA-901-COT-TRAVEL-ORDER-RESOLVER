"""Lancement du pipeline complet.

    python -m pipeline --text "Je voudrais aller de Porto-Novo à Abomey"
    python -m pipeline --audio message.mp3
    python -m pipeline --mic
    python -m pipeline --text "..." --json      # affiche aussi l'objet de requête final
"""
from __future__ import annotations

import argparse
import json
import sys

from pipeline.contract import new_request
from pipeline.orchestrator import Orchestrator

_CHOICES = {"1": "fon", "2": "fra", "3": "eng"}


def ask_language(req: dict) -> str | None:
    print("Je n’ai pas reconnu votre langue. / I did not recognise your language.")
    print("  1) Fongbe   2) Français   3) English")
    try:
        return _CHOICES.get(input("> ").strip())
    except EOFError:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline", description="Travel Order Resolver")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="demande écrite")
    src.add_argument("--audio", metavar="FICHIER", help="fichier audio (wav, mp3, ogg…)")
    src.add_argument("--mic", action="store_true", help="enregistrer au micro")
    parser.add_argument("--seconds", type=float, default=6, help="durée max d'enregistrement au micro")
    parser.add_argument("--no-play", action="store_true", help="ne pas jouer l'audio de la réponse")
    parser.add_argument("--json", action="store_true", help="afficher l'objet de requête final")
    args = parser.parse_args(argv)

    if args.text is not None:
        block = {"type": "text", "source": "arg", "text": args.text}
    elif args.audio:
        block = {"type": "audio", "source": "file", "file_path": args.audio}
    else:
        block = {"type": "audio", "source": "mic", "max_seconds": args.seconds}

    orchestrator = Orchestrator(play_audio=not args.no_play)
    req = orchestrator.handle(new_request(block), choose_language=ask_language)
    if args.json:
        json.dump(req, sys.stdout, ensure_ascii=False, indent=2)
        print()
    return 0 if req["status"] == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
