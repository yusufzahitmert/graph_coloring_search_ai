Coloration de graphe : module central

Prérequis : Python 3.12 recommandé (avec Python 3.14, le module `pygame.font` de pygame 2.6 ne fonctionne pas).
scipy sert uniquement à générer les graphes planaires ; pygame uniquement à la visualisation.

Installation :

```
python3.12 -m venv .venv                           # Windows : py -3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt          # macOS / Linux
.venv\Scripts\pip install -r requirements.txt      # Windows
```

Ensuite, utiliser `.venv/bin/python` (Windows : `.venv\Scripts\python`), ou activer le venv
(`source .venv/bin/activate`, Windows : `.venv\Scripts\activate`) puis `python`.

```
core/graph.py          Classe Graph + générateurs (Erdős–Rényi, « carte » planaire, K_n, C_n, Petersen)
core/common.py         INTERFACE COMMUNE : Result, Step, conflits/is_valid, run_measured (temps + mémoire)
core/welsh_powell.py   Algorithme glouton de référence (k_WP = borne supérieure)
core/backtracking.py   DFS avec retour arrière (CSP) : ordre des sommets, MRV, forward checking, brisure de symétrie
demo.py                Compare tous les algorithmes sur un même graphe
viz/                   Visualisation Pygame pas à pas + mode jeu (`python -m viz`, voir plus bas)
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

## Visualisation

Application Pygame qui **rejoue pas à pas** l'exécution d'un algorithme : l'algorithme est lancé
une seule fois, ses événements (`on_step`) sont enregistrés, puis rejoués en avant **et en arrière**.
Elle montre le sommet traité, les retours arrière (le sommet clignote), les domaines restants du
forward checking (petits points) et les domaines vides (cadre rouge).

Installation : voir « Prérequis » en haut (`requirements.txt`).

Lancement depuis la racine du dépôt : `.venv/bin/python -m viz` (Windows : `.venv\Scripts\python -m viz`),
ou `python -m viz` dans le venv activé.

```
viz/replay.py       rejeu des Step (avancer / reculer), indépendant de Pygame — testé par tests/test_replay.py
viz/algorithms.py   registre des algorithmes (ALGORITHMS) : y ajouter la recherche locale
viz/graphs.py       génération des graphes et positions des sommets
viz/drawing.py      dessin (graphe, texte, palette)      viz/widgets.py   boutons
viz/app.py          application : réglages, rejeu, mode jeu
```

| touche | action |
|---|---|
| Espace | lecture / pause |
| → / ← | un pas en avant / en arrière |
| + / − | vitesse (événements par seconde) |
| R | retour au début |
| Fin (ou F) | aller à la fin |
| G | nouveau graphe (graine suivante) |
| J | basculer rejeu / mode jeu |
| C | comparer (mode jeu) |
| Échap | quitter |

Les réglages (type de graphe, n, degré moyen, graine, k, algorithme, ordre, forward checking) se
changent avec les boutons du panneau de droite ; un clic sur la barre de progression permet de sauter
à une étape. Le rejeu est limité à 20 000 affectations, ou 20 000 itérations pour la recherche
locale (`MAX_NODES` dans `viz/algorithms.py`) : si la limite est atteinte, l'écran l'indique et
l'échec n'est pas prouvé.

**Recherche locale** : deux algorithmes partent d'une coloration aléatoire complète (souvent
invalide) et la modifient sommet par sommet pour faire baisser f = nombre d'arêtes en conflit.
L'**escalade** (options : nombre de *reprises* aléatoires, *mouvements de côté* autorisés sur un
plateau) prend à chaque pas le meilleur changement de couleur et repart d'une nouvelle coloration
quand elle est bloquée dans un minimum local. Le **recuit simulé** (options : température initiale
*T0*, coefficient de refroidissement *α*) accepte parfois un changement qui augmente f, avec la
probabilité exp(−Δf / T), puis devient de plus en plus strict à mesure que T diminue. La viz utilise
α = 0,9997 par défaut (contre 0,99995 dans `core`) pour que tout le refroidissement tienne dans les
20 000 itérations. Le panneau affiche f, la température T ou le numéro de reprise, et une courbe de
f (et de T pour le recuit) jusqu'à l'étape courante ; f y est recalculé à partir de la coloration
affichée, il est donc toujours égal au nombre d'arêtes rouges. Ces méthodes sont **incomplètes** :
elles n'explorent qu'une petite partie des colorations possibles, si bien qu'un échec ne prouve pas
qu'aucune k-coloration n'existe (contrairement à un échec du backtracking sans limite atteinte). Le
résultat s'affiche alors « non trouvé (pas une preuve) ».

**Mode jeu** : clic gauche sur un sommet = couleur suivante (1..k), clic droit = effacer ; les
conflits s'affichent en rouge. « Comparer » met votre coloration (valide ?, nombre de couleurs,
conflits) en face de celles de tous les algorithmes (Welsh–Powell, backtracking, escalade, recuit
simulé), avec les options choisies dans le panneau.

Test sans écran : `python -m pytest -q tests` (inclut `tests/test_viz_smoke.py`, qui dessine
quelques images avec `SDL_VIDEODRIVER=dummy`), ou
`SDL_VIDEODRIVER=dummy python -m viz --frames 30 --screenshot capture.png`.
