"""Recherche systématique : DFS avec retour arrière (backtracking), vue comme un CSP.

Formulation CSP : variables = sommets, domaines = {0..k-1},
contraintes = c(u) != c(v) pour chaque arête (u, v).

Formulation recherche : état = coloration partielle ; action = colorer le
prochain sommet ; but = tous colorés sans conflit. b = k, profondeur = n.
DFS plutôt que BFS : toutes les solutions sont à la profondeur n, la mémoire
de DFS est linéaire (O(n·k) avec les domaines) au lieu de O(k^n).

Options étudiées :
  ordering = "natural"  sommets dans l'ordre 0, 1, 2, ...
             "random"   ordre aléatoire fixé au départ
             "degree"   plus fort degré d'abord (statique, comme dans le plan)
             "mrv"      dynamique : sommet avec le MOINS de couleurs encore
                        possibles (Minimum Remaining Values), égalité départagée
                        par le nombre de voisins non colorés (heuristique du degré)
  forward_checking      après chaque affectation, retirer la couleur des domaines
                        des voisins ; si un domaine devient vide -> échec immédiat
  symmetry_breaking     les couleurs sont interchangeables : on n'essaie une
                        nouvelle couleur qu'une seule fois (couleur max utilisée + 1)
"""
import random
import sys
import time

from .common import Result, Step, colors_used, num_conflicts


class _Limit(Exception):
    pass


def backtracking(graph, k, ordering="degree", forward_checking=False,
                 symmetry_breaking=False, seed=None, max_nodes=None,
                 time_limit=None, on_step=None):
    n, adj = graph.n, graph.adj
    coloring = [None] * n
    domains = [set(range(k)) for _ in range(n)]   # modifiés seulement avec forward checking
    stats = {"nodes": 0, "backtracks": 0, "prunes": 0}
    t0 = time.perf_counter()
    emit = on_step or (lambda s: None)

    if ordering in ("natural", "random", "degree"):
        static_order = list(range(n))
        if ordering == "random":
            random.Random(seed).shuffle(static_order)
        elif ordering == "degree":
            static_order.sort(key=lambda v: -graph.degree(v))
    elif ordering != "mrv":
        raise ValueError("ordering inconnu : " + ordering)

    def legal_values(v):
        """Couleurs encore possibles pour v (domaine moins couleurs des voisins colorés)."""
        return domains[v] - {coloring[u] for u in adj[v] if coloring[u] is not None}

    def select_vertex(depth):
        if ordering != "mrv":
            return static_order[depth] if depth < n else None
        best, best_key = None, None
        for v in range(n):
            if coloring[v] is None:
                key = (len(legal_values(v)),
                       -sum(1 for u in adj[v] if coloring[u] is None))
                if best_key is None or key < best_key:
                    best, best_key = v, key
        return best

    def candidate_colors(v):
        values = sorted(legal_values(v))
        if symmetry_breaking:
            limit = max((c for c in coloring if c is not None), default=-1) + 1
            values = [c for c in values if c <= limit]
        return values

    def solve(depth):
        v = select_vertex(depth)
        if v is None:
            return True                      # tous les sommets colorés : but atteint
        for c in candidate_colors(v):
            if max_nodes is not None and stats["nodes"] >= max_nodes:
                raise _Limit
            if time_limit is not None and time.perf_counter() - t0 > time_limit:
                raise _Limit
            stats["nodes"] += 1
            coloring[v] = c
            emit(Step("assign", v, c, {"depth": depth}))

            removed, ok = [], True
            if forward_checking:
                for u in adj[v]:
                    if coloring[u] is None and c in domains[u]:
                        domains[u].discard(c)
                        removed.append(u)
                        emit(Step("domain", u, c))
                        if not domains[u]:      # plus aucune couleur pour u
                            ok = False
                            stats["prunes"] += 1
                            emit(Step("prune", u))
                            break

            if ok and solve(depth + 1):
                return True

            for u in removed:                   # annuler le forward checking
                domains[u].add(c)
            coloring[v] = None
            stats["backtracks"] += 1
            emit(Step("unassign", v, c, {"depth": depth}))
        return False

    old_limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old_limit, n + 1000))
    timed_out = False
    try:
        success = solve(0)
    except _Limit:
        success, timed_out = False, True
    finally:
        sys.setrecursionlimit(old_limit)

    emit(Step("done", info={"success": success, "timed_out": timed_out}))
    name = "Backtracking[%s%s%s]" % (ordering, "+FC" if forward_checking else "",
                                    "+SB" if symmetry_breaking else "")
    return Result(name, k, success, list(coloring), colors_used(coloring),
                  num_conflicts(graph, coloring), stats["nodes"], stats["backtracks"],
                  time.perf_counter() - t0, timed_out, extra={"prunes": stats["prunes"]})


def minimize_colors(graph, time_limit_per_k=10.0, **bt_options):
    """Cherche le plus petit k possible : part de k_WP (Welsh–Powell) et essaie
    k_WP - 1, k_WP - 2, ... avec le backtracking jusqu'au premier échec.
    Si ce dernier échec n'est pas dû à une limite, χ(G) est PROUVÉ."""
    from .welsh_powell import welsh_powell
    wp = welsh_powell(graph)
    best, history = wp, [wp]
    k = wp.colors_used - 1
    proven = False
    while k >= 1:
        r = backtracking(graph, k, time_limit=time_limit_per_k, **bt_options)
        history.append(r)
        if not r.success:
            proven = not r.timed_out
            break
        best = r
        k = r.colors_used - 1
    if k < 1:
        proven = True
    return {"best": best, "chromatic_number_proven": proven,
            "k_welsh_powell": wp.colors_used, "history": history}
