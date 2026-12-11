"""Éléments communs à tous les algorithmes : vérification d'une coloration,
format du résultat, événements pas à pas (pour la visualisation), mesures.

INTERFACE COMMUNE (à respecter aussi par la recherche locale) :
    resultat = algo(graph, k, ..., on_step=None)  ->  Result
on_step(Step) est appelé à chaque action de l'algorithme ; la visualisation
peut simplement stocker les Step dans une liste et les rejouer.
"""
import time
import tracemalloc
from dataclasses import dataclass, field


# ------------------------------------------------------------- vérification

def conflict_edges(graph, coloring):
    """Arêtes dont les deux extrémités ont la même couleur (sommets non colorés ignorés)."""
    return [(u, v) for u, v in graph.edges
            if coloring[u] is not None and coloring[u] == coloring[v]]


def num_conflicts(graph, coloring):
    """f(c) = |{(u, v) ∈ E : c(u) = c(v)}| — la fonction objectif de la recherche locale."""
    return len(conflict_edges(graph, coloring))


def is_valid(graph, coloring, k=None):
    """Coloration complète, dans {0..k-1}, sans aucun conflit."""
    if len(coloring) != graph.n or any(c is None for c in coloring):
        return False
    if k is not None and any(not 0 <= c < k for c in coloring):
        return False
    return num_conflicts(graph, coloring) == 0


def colors_used(coloring):
    return len({c for c in coloring if c is not None})


# ------------------------------------------------------------- résultat

@dataclass
class Result:
    algorithm: str
    k: int                       # nombre de couleurs autorisé
    success: bool                # coloration valide trouvée ?
    coloring: list               # meilleure coloration trouvée (peut être partielle / invalide)
    colors_used: int = 0
    conflicts: int = 0           # conflits restants dans `coloring`
    nodes: int = 0               # états explorés (affectations essayées / itérations)
    backtracks: int = 0          # retours arrière
    time_s: float = 0.0
    timed_out: bool = False      # arrêt à cause d'une limite (temps / nœuds) -> échec non prouvé
    peak_mem_kb: float = None    # rempli par run_measured(..., track_memory=True)
    extra: dict = field(default_factory=dict)   # infos spécifiques à un algorithme

    def summary(self):
        if self.success:
            status = "OK"
        elif self.extra.get("incomplete"):
            status = "NON TROUVÉ"     # recherche locale : un échec ne prouve rien
        else:
            status = "LIMITE" if self.timed_out else "ÉCHEC"
        return ("%-28s k=%-3s %-10s couleurs=%-3d conflits=%-4d nœuds=%-9d retours=%-9d %.3fs"
                % (self.algorithm, self.k, status, self.colors_used, self.conflicts,
                   self.nodes, self.backtracks, self.time_s))


# ------------------------------------------------------------- pas à pas

@dataclass
class Step:
    """Un événement de l'algorithme.
    kind : 'assign'    sommet `vertex` reçoit `color`
           'unassign'  retour arrière : `vertex` perd sa couleur
           'prune'     forward checking : le domaine de `vertex` est devenu vide
           'domain'    forward checking : `color` retirée du domaine de `vertex`
           'done'      fin (info['success'])
    La recherche locale pourra ajouter ses propres kinds ('move', 'restart', ...).
    """
    kind: str
    vertex: int = None
    color: int = None
    info: dict = field(default_factory=dict)


# ------------------------------------------------------------- mesures

def run_measured(algo, *args, track_memory=False, **kwargs):
    """Lance algo(*args, **kwargs) et mesure le temps (et le pic mémoire si demandé).
    tracemalloc ralentit l'exécution : ne mesurer la mémoire que dans des runs séparés."""
    if track_memory:
        tracemalloc.start()
    t0 = time.perf_counter()
    res = algo(*args, **kwargs)
    res.time_s = time.perf_counter() - t0
    if track_memory:
        res.peak_mem_kb = tracemalloc.get_traced_memory()[1] / 1024
        tracemalloc.stop()
    return res
