"""Temps de réponse d'un module, sur ses paires d'exemples (une paire = un scénario).

    python tests/latency.py normalization
    TOR_PLACE_LEVEL=quartier python tests/latency.py normalization --repeat 10

Mesure run() seul : ni démarrage de Python, ni lecture du JSON. Le premier appel (chargement des données) est
affiché à part, puis exclu des moyennes. À relancer quand le module change ; reporter la moyenne dans son README.
"""
import argparse
import copy
import importlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def timed(run, req: dict) -> float:
    req = copy.deepcopy(req)  # hors chronomètre : run() modifie la requête
    start = time.perf_counter()
    run(req)
    return (time.perf_counter() - start) * 1000


def main() -> None:
    parser = argparse.ArgumentParser(description="Temps de réponse d'un module, par paire d'exemples.")
    parser.add_argument("module", help="nom du dossier : normalization, response…")
    parser.add_argument("--repeat", type=int, default=200, help="appels par paire (défaut : 200)")
    args = parser.parse_args()

    pairs = sorted((Path(__file__).parent / args.module).glob("in_*.json"))
    if not pairs:
        parser.error(f"aucune paire dans tests/{args.module}/")
    run = importlib.import_module(f"pipeline.{args.module}").run
    requests = {p.stem[3:]: json.loads(p.read_text(encoding="utf-8")) for p in pairs}
    print(f"premier appel : {timed(run, next(iter(requests.values()))):.0f} ms")
    print("paire   moyenne   p95 (ms)")
    for name, req in requests.items():
        times = sorted(timed(run, req) for _ in range(args.repeat))
        print(f"{name:5} {sum(times) / len(times):9.2f} {times[int(0.95 * (len(times) - 1))]:9.2f}")


if __name__ == "__main__":
    main()
