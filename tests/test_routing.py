"""Plus court chemin : graphe d'exemple du document (distances fictives)."""
from pipeline.routing import build_graph, shortest_path

EDGES = [
    ("Cotonou", "Porto-Novo", 30), ("Cotonou", "Allada", 45), ("Porto-Novo", "Pobè", 75),
    ("Allada", "Bohicon", 85), ("Pobè", "Kétou", 60), ("Bohicon", "Kétou", 110),
    ("Bohicon", "Dassa", 90), ("Kétou", "Savè", 100), ("Dassa", "Savè", 40),
    ("Dassa", "Parakou", 195), ("Savè", "Parakou", 180),
]


def test_shortest_path_cotonou_parakou():
    path, km = shortest_path(build_graph(EDGES), "Cotonou", "Parakou")
    assert path == ["Cotonou", "Allada", "Bohicon", "Dassa", "Parakou"]
    assert km == 415


def test_no_path():
    graph = build_graph(EDGES + [("Kandi", "Malanville", 75)])
    assert shortest_path(graph, "Cotonou", "Kandi") is None


def test_graph_is_undirected():
    graph = build_graph(EDGES)
    assert graph["Bohicon"]["Allada"] == graph["Allada"]["Bohicon"] == 85
