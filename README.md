Coloration de graphe : module central

Prérequis : Python 3.10+, `pip install networkx scipy numpy pytest` (scipy sert uniquement à générer les graphes planaires).

```
core/graph.py          Classe Graph + générateurs (Erdős–Rényi, « carte » planaire, K_n, C_n, Petersen)
core/common.py         INTERFACE COMMUNE : Result, Step, conflits/is_valid, run_measured (temps + mémoire)
core/welsh_powell.py   Algorithme glouton de référence (k_WP = borne supérieure)
core/backtracking.py   DFS avec retour arrière (CSP) : ordre des sommets, MRV, forward checking, brisure de symétrie
demo.py                Compare tous les algorithmes sur un même graphe
tests/test_core.py     88 tests (valeurs de χ connues + comparaison avec la force brute)
```

Exécution : `python demo.py`, `python demo.py --planar --n 80 --k 4`, `python -m pytest -q tests`

## Contrat pour les autres parties

**Coloration** = liste de longueur n ; chaque élément est une couleur 0..k-1 ou `None` (sommet non coloré).
À l'affichage, on peut ajouter 1 (dans le plan, les couleurs vont de 1 à k).

**Chaque algorithme** suit cette signature et renvoie un `Result` :

```python
def hill_climbing(graph, k, ..., seed=None, max_iters=..., on_step=None) -> Result
```

- Champs de `Result` : `success, coloring, colors_used, conflicts, nodes` (états explorés / itérations),
  `backtracks, time_s, timed_out, peak_mem_kb, extra` (propre à l'algorithme : température, courbe de f, ...).
- La fonction objectif est déjà prête : `num_conflicts(graph, coloring)` = f(c) ; `conflict_edges(...)` donne les arêtes à surligner.
- `on_step(Step)` est appelé à chaque action. La visualisation peut faire
  `steps = []; algo(..., on_step=steps.append)` puis rejouer les étapes. Types émis par le backtracking :
  `assign`, `unassign` (retour arrière), `domain` (le FC retire une couleur d'un domaine), `prune` (domaine vide), `done`.
  La recherche locale peut ajouter ses propres types (`move`, `restart`, ... ; f et T dans `info`).
- Mesure du temps et de la mémoire : `run_measured(algo, graph, k, ..., track_memory=True)`.
- Pour réutiliser exactement les mêmes instances : `graph.save("g.json")` / `Graph.load("g.json")`.
  Pour les graphes planaires, `graph.pos` contient des coordonnées prêtes pour le dessin.

## Options du backtracking

| option | signification |
|---|---|
| `ordering="natural"/"random"/"degree"` | ordre statique des sommets (degree = « plus fort degré d'abord », comme dans le plan) |
| `ordering="mrv"` | dynamique : sommet ayant le moins de couleurs possibles (à égalité, celui qui a le plus de voisins non colorés) |
| `forward_checking=True` | après une affectation, retire la couleur des domaines des voisins ; retour arrière immédiat si un domaine devient vide |
| `symmetry_breaking=True` | les couleurs sont interchangeables : une nouvelle couleur n'est essayée qu'une seule fois |
| `time_limit`, `max_nodes` | limites ; si elles sont atteintes, `timed_out=True` (l'échec n'est alors pas prouvé) |

`minimize_colors(graph, ...)` part de k_WP puis essaie k_WP−1, k_WP−2, ... ; si le dernier échec n'est pas dû
à une limite, χ(G) est **prouvé**.
