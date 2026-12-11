"""Recherche locale : escalade (avec reprise aléatoire) et recuit simulé.

Formulation (problème d'optimisation, « état complet ») :
  état       = coloration COMPLÈTE c : V -> {0..k-1}, éventuellement invalide
  voisinage  = changer la couleur d'UN seul sommet
  objectif   = f(c) = nombre d'arêtes en conflit, à minimiser (f = 0 <=> solution)

Seuls les sommets en conflit peuvent faire baisser f : déplacer un sommet sans
conflit donne delta = (voisins ayant la nouvelle couleur) - 0 >= 0. On ne
considère donc que les sommets en conflit (comme « min-conflicts »).

Contrairement au backtracking, la recherche locale est INCOMPLÈTE : si elle ne
trouve pas de solution, cela ne prouve PAS qu'il n'en existe pas.

Événements émis (on_step) :
  'restart'  nouvelle coloration aléatoire (début ou reprise), info = {'f', 'restart'} ;
             suivi des 'move' qui posent cette coloration, marqués info['paint'] = True
  'move'     vrai mouvement : le sommet `vertex` prend la couleur `color`,
             info = {'f': ..., 'T': ...} (T seulement pour le recuit simulé)
  'done'     fin.
"""
import math
import random
import time

from .common import Result, Step, colors_used


class _State:
    """Coloration complète + compteurs maintenus en O(degré) à chaque mouvement.
    cnt[v][c] = nombre de voisins de v ayant la couleur c."""

    def __init__(self, graph, k, coloring):
        self.adj, self.k = graph.adj, k
        self.col = list(coloring)
        self.cnt = [[0] * k for _ in range(graph.n)]
        for v in range(graph.n):
            for u in self.adj[v]:
                self.cnt[v][self.col[u]] += 1
        self.f = sum(self.cnt[v][self.col[v]] for v in range(graph.n)) // 2
        self.conflicting = {v for v in range(graph.n) if self.cnt[v][self.col[v]] > 0}

    def delta(self, v, c):
        """Variation de f si le sommet v prend la couleur c."""
        return self.cnt[v][c] - self.cnt[v][self.col[v]]

    def _refresh(self, v):
        if self.cnt[v][self.col[v]] > 0:
            self.conflicting.add(v)
        else:
            self.conflicting.discard(v)

    def move(self, v, c):
        old = self.col[v]
        self.f += self.delta(v, c)
        self.col[v] = c
        for u in self.adj[v]:
            self.cnt[u][old] -= 1
            self.cnt[u][c] += 1
            self._refresh(u)
        self._refresh(v)


def _random_coloring(n, k, rng):
    return [rng.randrange(k) for _ in range(n)]


def _emit_new_coloring(emit, old, new, f, kind_info):
    """Événements pour passer de la coloration `old` à `new` (début ou reprise)."""
    emit(Step("restart", info=dict(kind_info, f=f)))
    for v, c in enumerate(new):
        if old[v] != c:
            emit(Step("move", v, c, {"f": f, "paint": True}))   # coloration posée, pas un vrai mouvement


def _result(name, graph, k, best_col, best_f, iters, t0, limit_hit, extra):
    return Result(name, k, best_f == 0, list(best_col), colors_used(best_col), best_f,
                  nodes=iters, backtracks=0, time_s=time.perf_counter() - t0,
                  timed_out=limit_hit and best_f > 0, extra=dict(extra, incomplete=True))


# ---------------------------------------------------------------- escalade

def hill_climbing(graph, k, restarts=50, max_sideways=0, max_iters=100_000,
                  seed=None, time_limit=None, on_step=None):
    """Escalade « plus forte pente » avec reprise aléatoire.

    À chaque itération : parmi tous les mouvements (sommet en conflit, nouvelle
    couleur), on choisit celui qui fait le plus baisser f (égalités tirées au hasard).
      - delta < 0   : on l'applique ;
      - delta = 0   : mouvement « de côté » sur un plateau, autorisé au plus
                      `max_sideways` fois de suite (0 = escalade pure) ;
      - sinon       : minimum local -> reprise aléatoire (s'il en reste).
    """
    rng = random.Random(seed)
    emit = on_step or (lambda s: None)
    t0 = time.perf_counter()
    n = graph.n

    state = _State(graph, k, _random_coloring(n, k, rng))
    _emit_new_coloring(emit, [None] * n, state.col, state.f, {"restart": 0})
    best_col, best_f = list(state.col), state.f
    iters = restarts_used = sideways = local_minima = 0
    f_history = [state.f]
    limit_hit = False

    while state.f > 0:
        if iters >= max_iters or (time_limit and time.perf_counter() - t0 > time_limit):
            limit_hit = True
            break
        best_d, moves = None, []
        for v in state.conflicting:
            for c in range(k):
                if c != state.col[v]:
                    d = state.delta(v, c)
                    if best_d is None or d < best_d:
                        best_d, moves = d, [(v, c)]
                    elif d == best_d:
                        moves.append((v, c))

        if best_d is not None and (best_d < 0 or (best_d == 0 and sideways < max_sideways)):
            sideways = sideways + 1 if best_d == 0 else 0
            v, c = rng.choice(moves)
            state.move(v, c)
            emit(Step("move", v, c, {"f": state.f}))
        else:
            local_minima += 1                     # bloqué : minimum local ou plateau épuisé
            if restarts_used >= restarts:
                break
            restarts_used += 1
            sideways = 0
            old = state.col
            state = _State(graph, k, _random_coloring(n, k, rng))
            _emit_new_coloring(emit, old, state.col, state.f, {"restart": restarts_used})

        iters += 1
        f_history.append(state.f)
        if state.f < best_f:
            best_col, best_f = list(state.col), state.f

    emit(Step("done", info={"success": best_f == 0, "timed_out": limit_hit, "f": best_f}))
    name = "Escalade[reprises=%d%s]" % (restarts, ", côté=%d" % max_sideways if max_sideways else "")
    return _result(name, graph, k, best_col, best_f, iters, t0, limit_hit,
                   {"restarts_used": restarts_used, "local_minima": local_minima,
                    "f_history": f_history})


# ---------------------------------------------------------------- recuit simulé

def simulated_annealing(graph, k, t0=1.0, alpha=0.99995, t_min=1e-3, max_iters=200_000,
                        seed=None, time_limit=None, on_step=None):
    """Recuit simulé.

    À chaque itération : un sommet en conflit au hasard et une nouvelle couleur au
    hasard. Si delta <= 0 on accepte ; sinon on accepte quand même avec la
    probabilité exp(-delta / T). La température décroît géométriquement
    (T <- alpha * T) : au début on explore (on accepte des dégradations pour sortir
    des minima locaux), à la fin on se comporte comme une escalade.
    """
    rng = random.Random(seed)
    emit = on_step or (lambda s: None)
    start = time.perf_counter()
    n = graph.n

    state = _State(graph, k, _random_coloring(n, k, rng))
    _emit_new_coloring(emit, [None] * n, state.col, state.f, {"restart": 0})
    best_col, best_f = list(state.col), state.f
    T, iters, accepted, worse_accepted = t0, 0, 0, 0
    f_history, t_history = [state.f], [T]
    limit_hit = False

    while state.f > 0 and k > 1:
        if iters >= max_iters or (time_limit and time.perf_counter() - start > time_limit):
            limit_hit = True
            break
        if T < t_min:
            break                                  # refroidi : arrêt
        v = rng.choice(tuple(state.conflicting))
        c = rng.randrange(k - 1)
        if c >= state.col[v]:
            c += 1                                 # couleur différente de l'actuelle
        d = state.delta(v, c)
        if d <= 0 or rng.random() < math.exp(-d / T):
            state.move(v, c)
            accepted += 1
            worse_accepted += d > 0
            emit(Step("move", v, c, {"f": state.f, "T": T}))
            if state.f < best_f:
                best_col, best_f = list(state.col), state.f
        T *= alpha
        iters += 1
        f_history.append(state.f)
        t_history.append(T)

    emit(Step("done", info={"success": best_f == 0, "timed_out": limit_hit, "f": best_f}))
    name = "Recuit simulé[T0=%g, α=%g]" % (t0, alpha)
    return _result(name, graph, k, best_col, best_f, iters, start, limit_hit,
                   {"accepted": accepted, "worse_accepted": worse_accepted, "final_T": T,
                    "f_history": f_history, "t_history": t_history})


# ---------------------------------------------------------------- moins de couleurs

def minimize_colors_local(graph, algo=simulated_annealing, **options):
    """Comme dans le plan : part de k_WP - 1 (Welsh–Powell) et diminue k tant que
    la recherche locale trouve une coloration valide. Le résultat est une borne
    supérieure de χ(G), jamais une preuve (recherche incomplète)."""
    from .welsh_powell import welsh_powell
    wp = welsh_powell(graph)
    best, history = wp, [wp]
    k = wp.colors_used - 1
    while k >= 1:
        r = algo(graph, k, **options)
        history.append(r)
        if not r.success:
            break
        best = r
        k = r.colors_used - 1
    return {"best": best, "k_welsh_powell": wp.colors_used, "history": history}
