"""Création des graphes et calcul des positions des sommets (indépendant de Pygame)."""
import math

import networkx as nx

from core import erdos_renyi_avg_degree, petersen_graph, random_planar

GRAPH_KINDS = {
    "erdos_renyi": "Erdős–Rényi",
    "planar": "Planaire (carte)",
    "petersen": "Petersen",
}

LAYOUT_SEED = 42        # graine fixe : le même graphe est toujours dessiné de la même façon


def make_graph(kind, n, avg_degree, seed):
    if kind == "erdos_renyi":
        return erdos_renyi_avg_degree(n, avg_degree, seed)
    if kind == "planar":
        return random_planar(n, seed)
    if kind == "petersen":
        g = petersen_graph()
        # dessin classique : pentagone extérieur + étoile intérieure
        g.pos = [_polar(1.0, i) for i in range(5)] + [_polar(0.45, i) for i in range(5)]
        return g
    raise ValueError("type de graphe inconnu : " + kind)


def _polar(r, i):
    a = math.pi / 2 + 2 * math.pi * i / 5
    return (r * math.cos(a), -r * math.sin(a))


def layout(graph):
    """Positions normalisées dans [0, 1]² : graph.pos s'il existe, sinon spring_layout."""
    if graph.pos is not None:
        pts = list(graph.pos)
    else:
        # Un sommet virtuel relié faiblement à tous les autres empêche les sommets
        # isolés / petites composantes d'être rejetés loin et d'écraser le dessin.
        g = graph.to_networkx()
        nx.set_edge_attributes(g, 1.0, "weight")
        hub = graph.n
        g.add_edges_from(((hub, v) for v in range(graph.n)), weight=0.02)
        p = nx.spring_layout(g, seed=LAYOUT_SEED, weight="weight")
        pts = [tuple(p[v]) for v in range(graph.n)]
    if not pts:
        return []
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    w, h = (max(xs) - min(xs)) or 1.0, (max(ys) - min(ys)) or 1.0
    return [((x - min(xs)) / w, (y - min(ys)) / h) for x, y in pts]
