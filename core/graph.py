"""Représentation d'un graphe non orienté et générateurs d'instances.

Utilisé par TOUS les modules (algorithmes, visualisation, expériences).
Les sommets sont numérotés 0..n-1. Une coloration est une liste de longueur n
dont chaque case contient une couleur 0..k-1, ou None si le sommet n'est pas coloré.
"""
import json
import random


class Graph:
    def __init__(self, n, edges=(), pos=None):
        self.n = n
        self.adj = [set() for _ in range(n)]   # listes d'adjacence
        self.pos = pos                          # positions (x, y) optionnelles, pour l'affichage
        for u, v in edges:
            self.add_edge(u, v)

    def add_edge(self, u, v):
        if u == v:
            raise ValueError("boucle interdite : (%d, %d)" % (u, v))
        self.adj[u].add(v)
        self.adj[v].add(u)

    @property
    def edges(self):
        return [(u, v) for u in range(self.n) for v in sorted(self.adj[u]) if u < v]

    @property
    def m(self):
        return sum(len(a) for a in self.adj) // 2

    def degree(self, v):
        return len(self.adj[v])

    def average_degree(self):
        return 2 * self.m / self.n if self.n else 0.0

    def density(self):
        return self.m / (self.n * (self.n - 1) / 2) if self.n > 1 else 0.0

    def __repr__(self):
        return "Graph(n=%d, m=%d, degré moyen=%.2f)" % (self.n, self.m, self.average_degree())

    # --- sauvegarde / chargement (pour rejouer exactement les mêmes instances) ---
    def to_dict(self):
        return {"n": self.n, "edges": self.edges, "pos": self.pos}

    @classmethod
    def from_dict(cls, d):
        pos = [tuple(p) for p in d["pos"]] if d.get("pos") else None
        return cls(d["n"], [tuple(e) for e in d["edges"]], pos)

    def save(self, path):
        with open(path, "w") as f:
            json.dump(self.to_dict(), f)

    @classmethod
    def load(cls, path):
        with open(path) as f:
            return cls.from_dict(json.load(f))

    def to_networkx(self):
        import networkx as nx
        g = nx.Graph()
        g.add_nodes_from(range(self.n))
        g.add_edges_from(self.edges)
        return g


# ---------------------------------------------------------------- générateurs

def erdos_renyi(n, p, seed=None):
    """G(n, p) : chaque arête possible existe indépendamment avec probabilité p."""
    rng = random.Random(seed)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < p]
    return Graph(n, edges)


def erdos_renyi_avg_degree(n, d, seed=None):
    """G(n, p) avec p choisi pour obtenir un degré moyen ≈ d (p = d / (n-1)).
    Pratique pour l'étude de la transition de phase (d ≈ 4,7 pour k = 3)."""
    return erdos_renyi(n, min(1.0, d / (n - 1)), seed)


def random_planar(n, seed=None):
    """Graphe planaire de type « carte » : triangulation de Delaunay de n points
    aléatoires. Planaire, donc 4-colorable (théorème des quatre couleurs)."""
    import numpy as np
    from scipy.spatial import Delaunay
    rng = np.random.default_rng(seed)
    # Échantillonnage avec distance minimale entre points : évite les sommets
    # superposés à l'affichage (et les « régions » minuscules de la carte).
    d_min = 0.5 / np.sqrt(n)
    pts = []
    for _ in range(200 * n):
        if len(pts) == n:
            break
        p = rng.random(2)
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 >= d_min ** 2 for q in pts):
            pts.append(p)
    while len(pts) < n:                      # sécurité (n'arrive pas en pratique)
        pts.append(rng.random(2))
    pts = np.array(pts)
    edges = set()
    for a, b, c in Delaunay(pts).simplices:
        for u, v in ((a, b), (b, c), (a, c)):
            edges.add((int(min(u, v)), int(max(u, v))))
    return Graph(n, sorted(edges), [tuple(map(float, p)) for p in pts])


# Petits graphes classiques au nombre chromatique connu (tests, démos)

def complete_graph(n):          # χ = n
    return Graph(n, [(u, v) for u in range(n) for v in range(u + 1, n)])


def cycle_graph(n):             # χ = 2 si n pair, 3 si n impair
    return Graph(n, [(i, (i + 1) % n) for i in range(n)])


def petersen_graph():           # χ = 3
    outer = [(i, (i + 1) % 5) for i in range(5)]
    spokes = [(i, i + 5) for i in range(5)]
    inner = [(5 + i, 5 + (i + 2) % 5) for i in range(5)]
    return Graph(10, outer + spokes + inner)
