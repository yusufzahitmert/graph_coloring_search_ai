"""Démo rapide du cœur : génère un graphe, compare Welsh–Powell et les variantes
du backtracking, puis cherche le nombre minimal de couleurs.

    python demo.py                       # G(n=60, degré moyen 4.7), k = 3
    python demo.py --n 100 --d 4 --k 3
    python demo.py --planar --n 80 --k 4
"""
import argparse

from core import (backtracking, erdos_renyi_avg_degree, minimize_colors,
                  random_planar, welsh_powell)

p = argparse.ArgumentParser()
p.add_argument("--n", type=int, default=60)
p.add_argument("--d", type=float, default=4.7, help="degré moyen visé (Erdős–Rényi)")
p.add_argument("--k", type=int, default=3)
p.add_argument("--planar", action="store_true")
p.add_argument("--seed", type=int, default=0)
p.add_argument("--limit", type=float, default=5.0, help="limite de temps par run (s)")
a = p.parse_args()

g = random_planar(a.n, a.seed) if a.planar else erdos_renyi_avg_degree(a.n, a.d, a.seed)
print(g, "\n")
print(welsh_powell(g).summary())
for ordering in ("natural", "random", "degree", "mrv"):
    for fc in (False, True):
        r = backtracking(g, a.k, ordering=ordering, forward_checking=fc,
                         seed=a.seed, time_limit=a.limit)
        print(r.summary())

out = minimize_colors(g, time_limit_per_k=a.limit, ordering="mrv", forward_checking=True)
print("\nWelsh–Powell : %d couleurs -> meilleur trouvé : %d couleurs (χ %s)"
      % (out["k_welsh_powell"], out["best"].colors_used,
         "prouvé" if out["chromatic_number_proven"] else "non prouvé (limite atteinte)"))
