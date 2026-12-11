import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core import *  # noqa

ALGOS = [lambda g, k, **kw: hill_climbing(g, k, **kw),
         lambda g, k, **kw: hill_climbing(g, k, max_sideways=100, **kw),
         lambda g, k, **kw: simulated_annealing(g, k, **kw)]


@pytest.mark.parametrize("algo", ALGOS)
@pytest.mark.parametrize("seed", range(5))
def test_result_is_consistent(algo, seed):
    g = erdos_renyi_avg_degree(60, 4.5, seed)
    r = algo(g, 3, seed=seed, max_iters=3000)
    assert len(r.coloring) == g.n and all(0 <= c < 3 for c in r.coloring)
    assert r.conflicts == num_conflicts(g, r.coloring)
    assert r.success == (r.conflicts == 0)
    if r.success:
        assert is_valid(g, r.coloring, 3)


def test_incremental_state_matches_full_recount():
    import random
    from core.local_search import _State
    g = erdos_renyi(40, 0.2, seed=1)
    rng = random.Random(0)
    st = _State(g, 4, [rng.randrange(4) for _ in range(g.n)])
    for _ in range(500):
        v, c = rng.randrange(g.n), rng.randrange(4)
        if c != st.col[v]:
            st.move(v, c)
        assert st.f == num_conflicts(g, st.col)
        assert st.conflicting == {u for e in conflict_edges(g, st.col) for u in e}


@pytest.mark.parametrize("seed", range(3))
def test_annealing_solves_easy_instances(seed):
    assert simulated_annealing(random_planar(100, seed), 4, seed=seed).success
    assert simulated_annealing(cycle_graph(20), 2, seed=seed).success


def test_never_claims_impossible_as_success():
    g = complete_graph(5)                       # χ = 5 : aucune 4-coloration
    for algo in ALGOS:
        r = algo(g, 4, seed=0, max_iters=2000)
        assert not r.success and r.conflicts >= 1


def test_steps_replay_to_final_coloring():
    """Rejouer les 'move' donne la dernière coloration courante (f du dernier move)."""
    g = random_planar(50, seed=0)
    for algo in ALGOS:
        steps = []
        r = algo(g, 4, seed=1, max_iters=5000, on_step=steps.append)
        col = [None] * g.n
        for s in steps:
            if s.kind == "move":
                col[s.vertex] = s.color
        assert steps[-1].kind == "done" and None not in col
        if r.success:
            assert col == r.coloring


def test_histories_and_limits():
    g = erdos_renyi_avg_degree(100, 4.7, seed=5)
    r = simulated_annealing(g, 3, seed=0, max_iters=1000)
    assert len(r.extra["f_history"]) == len(r.extra["t_history"]) == r.nodes + 1
    if not r.success:
        assert r.timed_out
    g2 = random_planar(60, seed=2)
    out = minimize_colors_local(g2, seed=0)
    assert is_valid(g2, out["best"].coloring)
    assert out["best"].colors_used <= out["k_welsh_powell"]


def test_failure_is_labelled_not_proven():
    r = hill_climbing(complete_graph(5), 4, seed=0, restarts=2)
    assert r.extra["incomplete"] and "NON TROUVÉ" in r.summary()
