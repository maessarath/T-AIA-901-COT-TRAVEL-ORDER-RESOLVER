"""Étapes 9 et 10 · Graphe et plus court chemin (Maéssarath).

Étape 9 — load_graph() : construit la liste d'adjacence une seule fois, au lancement.
Étape 10 — run(req, graph)
    Lit : ``normalized`` (et ``positions`` si besoin).
    Écrit : ``route`` = {"path", "distance_km", "algorithm"}.
Erreurs : NO_PATH.

Implémentation de référence : Dijkstra sur data/edges_benin.csv (distances d'exemple, à remplacer).
"""
from __future__ import annotations

import heapq

from pipeline.contract import ErrorCode, Step, fail
from pipeline.referential import edges

Graph = dict[str, dict[str, float]]
_GRAPH: Graph | None = None


def build_graph(edge_list: list[tuple[str, str, float]]) -> Graph:
    """Liste d'adjacence non orientée : ville -> {voisin: distance_km}."""
    graph: Graph = {}
    for a, b, km in edge_list:
        graph.setdefault(a, {})[b] = km
        graph.setdefault(b, {})[a] = km
    return graph


def load_graph() -> Graph:
    """Étape 9 : appelée une fois au démarrage, puis réutilisée."""
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph(edges())
    return _GRAPH


def shortest_path(graph: Graph, start: str, goal: str) -> tuple[list[str], float] | None:
    dist = {start: 0.0}
    came_from: dict[str, str] = {}
    queue = [(0.0, start)]
    done = set()
    while queue:
        d, city = heapq.heappop(queue)
        if city in done:
            continue
        done.add(city)
        if city == goal:
            path = [goal]
            while path[-1] != start:
                path.append(came_from[path[-1]])
            return path[::-1], d
        for neighbour, km in graph.get(city, {}).items():
            new = d + km
            if new < dist.get(neighbour, float("inf")):
                dist[neighbour] = new
                came_from[neighbour] = city
                heapq.heappush(queue, (new, neighbour))
    return None


def run(req: dict, graph: Graph | None = None) -> dict:
    graph = graph or load_graph()
    norm = req.get("normalized") or {}
    stops = [norm.get("departure"), *norm.get("via", []), norm.get("destination")]
    path, total = [stops[0]], 0.0
    for a, b in zip(stops, stops[1:]):
        found = shortest_path(graph, a, b)
        if found is None:
            return fail(req, ErrorCode.NO_PATH, Step.ROUTE, f"No path between {a} and {b}.")
        path += found[0][1:]
        total += found[1]
    req["route"] = {"path": path, "distance_km": round(total), "algorithm": "dijkstra"}
    return req
