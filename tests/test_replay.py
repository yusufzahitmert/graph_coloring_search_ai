"""Tests du rejeu (viz/replay.py) : indépendants de Pygame."""
import pytest

from core import (Step, backtracking, complete_graph, cycle_graph,
                  erdos_renyi_avg_degree, petersen_graph, random_planar, welsh_powell)
from viz.algorithms import ALGORITHMS, record
from viz.replay import Replay, describe

GRAPHS = {
    "petersen": petersen_graph(),
    "C7": cycle_graph(7),
    "K4": complete_graph(4),
    "er30": erdos_renyi_avg_degree(30, 4.0, seed=1),
    "er40": erdos_renyi_avg_degree(40, 5.0, seed=2),
    "planar25": random_planar(25, seed=3),
}
BT_VARIANTS = [(o, fc) for o in ("natural", "random", "degree", "mrv") for fc in (False, True)]


def run_bt(graph, k, ordering, fc, max_nodes=None):
    steps = []
    r = backtracking(graph, k, ordering=ordering, forward_checking=fc, seed=0,
                     max_nodes=max_nodes, on_step=steps.append)
    return r, steps


def assert_initial(rp):
    assert rp.i == 0
    assert rp.coloring == [None] * rp.n
    assert rp.nodes == 0 and rp.backtracks == 0 and rp.depth == 0
    if rp.domains is not None:
        assert all(d == set(range(rp.k)) for d in rp.domains)


@pytest.mark.parametrize("name", GRAPHS)
@pytest.mark.parametrize("k", [2, 3, 4])
@pytest.mark.parametrize("ordering,fc", BT_VARIANTS)
def test_backtracking_forward_then_backward(name, k, ordering, fc):
    g = GRAPHS[name]
    r, steps = run_bt(g, k, ordering, fc, max_nodes=20_000)   # limite : tests rapides
    rp = Replay(g.n, k, steps, track_domains=fc)
    while rp.forward():
        pass
    assert rp.coloring == r.coloring
    assert rp.nodes == r.nodes and rp.backtracks == r.backtracks
    while rp.backward():
        pass
    assert_initial(rp)


@pytest.mark.parametrize("ordering,fc", BT_VARIANTS)
def test_limit_reached(ordering, fc):
    g = erdos_renyi_avg_degree(60, 4.7, seed=0)
    r, steps = run_bt(g, 3, ordering, fc, max_nodes=300)
    rp = Replay(g.n, 3, steps, track_domains=fc)
    rp.seek(len(rp))
    assert rp.coloring == r.coloring
    rp.seek(0)
    assert_initial(rp)


@pytest.mark.parametrize("name", GRAPHS)
def test_welsh_powell(name):
    g = GRAPHS[name]
    steps = []
    r = welsh_powell(g, on_step=steps.append)
    rp = Replay(g.n, r.k, steps)
    rp.seek(len(rp))
    assert rp.coloring == r.coloring
    rp.seek(0)
    assert_initial(rp)


def test_backward_matches_forward_at_every_step():
    """L'état atteint en reculant doit être identique à celui atteint en avançant."""
    g = erdos_renyi_avg_degree(25, 4.5, seed=5)
    _, steps = run_bt(g, 3, "mrv", True)
    rp = Replay(g.n, 3, steps, track_domains=True)
    snapshots = []
    while True:
        snapshots.append((list(rp.coloring), [set(d) for d in rp.domains], rp.nodes,
                          rp.backtracks, rp.depth))
        if not rp.forward():
            break
    for j in range(len(steps), -1, -1):
        rp.seek(j)
        assert (rp.coloring, rp.domains, rp.nodes, rp.backtracks, rp.depth) == snapshots[j]


def test_forward_checking_domains_are_consistent():
    """Au fil du rejeu, aucune couleur d'un voisin coloré ne reste dans le domaine
    d'un sommet non coloré (c'est exactement ce que garantit le forward checking)."""
    g = erdos_renyi_avg_degree(30, 4.0, seed=7)
    _, steps = run_bt(g, 3, "degree", True)
    rp = Replay(g.n, 3, steps, track_domains=True)
    while rp.forward():
        # vérifié juste avant une nouvelle affectation : la propagation précédente est terminée
        if not rp.at_end and rp.steps[rp.i].kind == "assign":
            for v in range(g.n):
                if rp.coloring[v] is None:
                    for u in g.adj[v]:
                        assert rp.coloring[u] not in rp.domains[v]


def test_move_events_are_reversible():
    steps = [Step("move", 0, 1), Step("move", 1, 0), Step("move", 0, 2), Step("done")]
    rp = Replay(3, 3, steps)
    rp.seek(4)
    assert rp.coloring == [2, 0, None]
    rp.seek(2)
    assert rp.coloring == [1, 0, None]
    rp.seek(0)
    assert rp.coloring == [None, None, None]


def test_registry_record_and_descriptions():
    g = petersen_graph()
    for key, spec in ALGORITHMS.items():
        options = spec.default_options()
        r, steps = record(key, g, 3, options)
        rp = Replay(g.n, 3 if spec.uses_k else r.k, steps,
                    track_domains=spec.tracks_domains(options))
        rp.seek(len(rp))
        assert rp.coloring == r.coloring
        assert r.success
        for s in [None] + steps:
            assert describe(s)
    assert "Retour arrière : le sommet 5 perd la couleur 3." == describe(Step("unassign", 5, 2))


def test_depth_matches_algorithm():
    """Après l'affectation faite à la profondeur d de la DFS, d + 1 sommets sont colorés."""
    g = erdos_renyi_avg_degree(30, 4.7, seed=4)
    _, steps = run_bt(g, 3, "mrv", True, max_nodes=2000)
    rp = Replay(g.n, 3, steps, track_domains=True)
    while rp.forward():
        if rp.last_step.kind == "assign":
            assert rp.depth == rp.last_step.info["depth"] + 1
        elif rp.last_step.kind == "unassign":
            assert rp.depth == rp.last_step.info["depth"]


# ------------------------------------------------------------------ recherche locale

from core import hill_climbing, num_conflicts, simulated_annealing  # noqa: E402
from viz.replay import conflict_series, info_series  # noqa: E402


def test_info_series():
    steps = [Step("restart", info={"f": 5, "restart": 0}), Step("move", 0, 1, {"f": 4, "T": 1.0}),
             Step("move", 1, 0, {"f": 3, "T": 0.5}), Step("done", info={"f": 1})]
    assert info_series(steps, "f") == [None, 5, 4, 3, 3]           # 'done' ignoré
    assert info_series(steps, "T") == [None, None, 1.0, 0.5, 0.5]
    assert info_series(steps, "restart") == [None, 0, 0, 0, 0]


@pytest.mark.parametrize("seed", range(3))
def test_simulated_annealing_replay(seed):
    g = erdos_renyi_avg_degree(30, 3.5, seed=seed)
    steps = []
    r = simulated_annealing(g, 4, seed=seed, max_iters=5000, on_step=steps.append)
    rp = Replay(g.n, 4, steps)
    f = conflict_series(g, steps)
    # 1 'restart' + n 'move' pour la coloration initiale ; ensuite, après chaque
    # mouvement accepté, le f calculé sur l'écran est aussi celui annoncé par l'algorithme
    rp.seek(1 + g.n)
    while rp.forward():
        assert f[rp.i] == num_conflicts(g, rp.coloring)
        if rp.last_step.kind == "move":
            assert f[rp.i] == rp.last_step.info["f"]
    if r.success:
        assert rp.coloring == r.coloring
    rp.seek(0)
    assert_initial(rp)
    assert f[0] == 0


@pytest.mark.parametrize("restarts,sideways", [(50, 0), (10, 50), (0, 200)])
def test_hill_climbing_replay(restarts, sideways):
    g = erdos_renyi_avg_degree(40, 4.0, seed=3)
    steps = []
    r = hill_climbing(g, 3, restarts=restarts, max_sideways=sideways, seed=1,
                      max_iters=5000, on_step=steps.append)
    rp = Replay(g.n, 3, steps)
    f = conflict_series(g, steps)
    # f calculé = conflits de l'écran à CHAQUE étape, y compris pendant les reprises
    # (où le f de l'événement est celui de la nouvelle coloration complète)
    while rp.forward():
        assert f[rp.i] == num_conflicts(g, rp.coloring)
    if r.success:
        assert rp.coloring == r.coloring
    assert rp.info_at("restart") == r.extra["restarts_used"]
    # et au moins une reprise a bien eu lieu quand elles sont autorisées
    if restarts:
        assert r.extra["restarts_used"] > 0
    rp.seek(0)
    assert_initial(rp)


def test_local_search_descriptions():
    assert describe(Step("restart", info={"f": 7, "restart": 0})).startswith("Départ")
    text = describe(Step("restart", info={"f": 7, "restart": 3}))
    assert "Reprise aléatoire n° 3" in text and "f = 7" in text
    assert describe(Step("move", 2, 0, {"f": 4, "T": 0.5})) == \
        "Déplacement : le sommet 2 passe à la couleur 1 (T = 0.500)."
    assert describe(Step("move", 2, 0, {"f": 4})) == \
        "Déplacement : le sommet 2 passe à la couleur 1."
    done = Step("done", info={"success": False, "timed_out": False})
    assert "ne prouve rien" in describe(done, complete=False)
    assert "échec prouvé" in describe(done, complete=True)


@pytest.mark.parametrize("ordering,fc", [("mrv", True), ("natural", False)])
def test_conflict_series_backtracking(ordering, fc):
    """Le backtracking ne crée jamais de conflit ; assign/unassign sont bien suivis."""
    g = erdos_renyi_avg_degree(30, 4.7, seed=2)
    _, steps = run_bt(g, 3, ordering, fc, max_nodes=2000)
    assert set(conflict_series(g, steps)) == {0}


def test_conflict_series_by_hand():
    g = cycle_graph(3)                       # triangle 0-1-2
    steps = [Step("move", 0, 0), Step("move", 1, 0), Step("move", 2, 0),
             Step("move", 1, 1), Step("unassign", 2, 0), Step("done")]
    assert conflict_series(g, steps) == [0, 0, 1, 3, 1, 0, 0]


# ------------------------------------------------------------------ étapes logiques

from viz.replay import group_steps  # noqa: E402


def test_group_steps_identity_without_restart():
    g = erdos_renyi_avg_degree(25, 4.5, seed=1)
    _, steps = run_bt(g, 3, "mrv", True, max_nodes=500)
    assert group_steps(steps) == list(range(len(steps) + 1))


def test_group_steps_by_hand():
    paint = {"f": 2, "paint": True}
    steps = [Step("restart", info={"f": 2, "restart": 0}),
             Step("move", 0, 1, paint), Step("move", 1, 0, paint), Step("move", 2, 1, paint),
             Step("move", 0, 2, {"f": 1}),                  # vrai mouvement
             Step("restart", info={"f": 3, "restart": 1}),
             Step("move", 1, 1, {"f": 3, "paint": True}),
             Step("move", 0, 0, {"f": 3, "T": 0.4}),        # vrai mouvement (recuit)
             Step("done", info={"f": 1})]
    assert group_steps(steps) == [0, 4, 5, 7, 8, 9]


def test_group_steps_sideways_move_right_after_restart():
    """Cas que l'ancienne règle (même f, pas de T, sommets croissants) rattachait à tort
    à la reprise : un vrai mouvement de côté (Δf = 0, même f que la nouvelle coloration),
    sur un sommet de numéro plus grand que le dernier repeint. Grâce à 'paint', c'est
    une étape à part."""
    steps = [Step("restart", info={"f": 4, "restart": 2}),
             Step("move", 1, 0, {"f": 4, "paint": True}),
             Step("move", 3, 2, {"f": 4, "paint": True}),
             Step("move", 7, 1, {"f": 4}),                  # de côté, sommet 7 > 3
             Step("move", 8, 0, {"f": 4}),                  # encore de côté
             Step("done", info={"f": 4})]
    assert group_steps(steps) == [0, 3, 4, 5, 6]
    rp = Replay(9, 3, steps)
    rp.step_forward()
    assert rp.current_event.kind == "restart" and rp.coloring[7] is None
    rp.step_forward()
    assert rp.current_event is steps[3] and rp.coloring[7] == 1


@pytest.mark.parametrize("seed", range(6))
def test_paint_moves_match_groups_in_real_runs(seed):
    """Escalade avec mouvements de côté : les étapes de plusieurs événements sont
    exactement « restart + moves peints », et aucun vrai mouvement n'y entre."""
    g = erdos_renyi_avg_degree(40, 4.7, seed=seed)
    steps = []
    hill_climbing(g, 3, restarts=20, max_sideways=200, seed=seed, max_iters=3000,
                  on_step=steps.append)
    bounds = group_steps(steps)
    for a, b in zip(bounds, bounds[1:]):
        group = steps[a:b]
        if group[0].kind == "restart":
            assert all(s.kind == "move" and s.info.get("paint") for s in group[1:])
        else:
            assert len(group) == 1 and not group[0].info.get("paint")
    assert sum(1 for s in steps if s.info.get("paint")) == sum(
        b - a - 1 for a, b in zip(bounds, bounds[1:]))


def _check_groups(g, steps, strictly_improving):
    """Chaque reprise = 1 étape ; après elle, l'écran montre exactement la nouvelle
    coloration (f annoncé) ; toutes les autres étapes sont des événements seuls.
    strictly_improving : escalade sans mouvement de côté, où tout vrai mouvement fait
    baisser f (le recuit, lui, accepte aussi Δf = 0)."""
    rp = Replay(g.n, 3, steps)
    while rp.step_forward():
        ev = rp.current_event
        if ev.kind == "restart":
            assert None not in rp.coloring
            assert num_conflicts(g, rp.coloring) == ev.info["f"]
            nxt = steps[rp.i] if not rp.at_end else None
            if nxt is not None and nxt.kind == "move" and strictly_improving:
                assert nxt.info["f"] < ev.info["f"]       # vrai mouvement : f baisse
        else:
            assert rp.i - rp.bounds[rp.pos - 1] == 1
    return rp


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("sideways", [0, 50])
def test_hill_climbing_restarts_are_single_steps(seed, sideways):
    g = erdos_renyi_avg_degree(40, 4.7, seed=seed)
    steps = []
    r = hill_climbing(g, 3, restarts=10, max_sideways=sideways, seed=seed,
                      max_iters=3000, on_step=steps.append)
    rp = _check_groups(g, steps, strictly_improving=(sideways == 0))
    groups = [rp.bounds[j + 1] - rp.bounds[j] for j in range(rp.n_steps)]
    assert sum(size > 1 for size in groups) == 1 + r.extra["restarts_used"]
    if r.success:
        assert rp.coloring == r.coloring
    while rp.step_backward():
        pass
    assert_initial(rp)


@pytest.mark.parametrize("seed", range(3))
def test_simulated_annealing_initial_coloring_is_one_step(seed):
    g = erdos_renyi_avg_degree(30, 4.0, seed=seed)
    steps = []
    simulated_annealing(g, 3, seed=seed, max_iters=2000, on_step=steps.append)
    rp = _check_groups(g, steps, strictly_improving=False)
    assert rp.bounds[1] == 1 + g.n                  # restart + n sommets peints
    assert rp.n_steps == len(steps) - g.n


def test_logical_navigation():
    g = erdos_renyi_avg_degree(30, 4.0, seed=0)
    steps = []
    simulated_annealing(g, 3, seed=0, max_iters=500, on_step=steps.append)
    rp = Replay(g.n, 3, steps)
    rp.seek(5)                                       # au milieu de la coloration initiale
    assert rp.pos == 0 and rp.current_event is None
    assert rp.step_backward() and rp.i == 0          # retour au début de l'étape
    assert not rp.step_backward()
    assert rp.step_forward() and rp.pos == 1 and rp.i == 1 + g.n
    rp.goto(10 ** 9)
    assert rp.pos == rp.n_steps and rp.at_end and not rp.step_forward()
    rp.goto(-3)
    assert_initial(rp)
