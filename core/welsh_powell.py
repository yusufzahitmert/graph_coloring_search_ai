"""Référence (non IA) : algorithme glouton de Welsh–Powell.

1. Trier les sommets par degré décroissant.
2. Prendre la couleur suivante ; parcourir la liste et donner cette couleur à
   chaque sommet non coloré qui n'a aucun voisin déjà de cette couleur.
3. Recommencer tant qu'il reste des sommets non colorés.

Rapide (O(n²) ici) mais sans garantie d'optimalité. Son nombre de couleurs k_WP
est une borne supérieure de χ(G) : on cherchera ensuite à faire mieux.
"""
import time

from .common import Result, Step, colors_used, num_conflicts


def welsh_powell(graph, on_step=None):
    t0 = time.perf_counter()
    order = sorted(range(graph.n), key=lambda v: -graph.degree(v))
    coloring = [None] * graph.n
    color = 0
    steps = 0
    while any(c is None for c in coloring):
        for v in order:
            if coloring[v] is None and all(coloring[u] != color for u in graph.adj[v]):
                coloring[v] = color
                steps += 1
                if on_step:
                    on_step(Step("assign", v, color))
        color += 1
    if on_step:
        on_step(Step("done", info={"success": True}))
    k = colors_used(coloring)
    return Result("Welsh-Powell", k, True, coloring, k, num_conflicts(graph, coloring),
                  nodes=steps, time_s=time.perf_counter() - t0)
