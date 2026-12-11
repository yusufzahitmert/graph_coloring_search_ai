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
