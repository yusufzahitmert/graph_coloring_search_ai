import itertools
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core import *  # noqa

VARIANTS = [dict(ordering=o, forward_checking=fc, symmetry_breaking=sb)
            for o in ("natural", "random", "degree", "mrv")
            for fc in (False, True) for sb in (False, True)]

KNOWN = [(complete_graph(5), 5), (cycle_graph(6), 2), (cycle_graph(7), 3),
         (petersen_graph(), 3)]


def brute_force_colorable(g, k):
    return any(is_valid(g, list(c)) for c in itertools.product(range(k), repeat=g.n))


@pytest.mark.parametrize("g,chi", KNOWN)
@pytest.mark.parametrize("opts", VARIANTS)
def test_known_chromatic_numbers(g, chi, opts):
    ok = backtracking(g, chi, seed=1, **opts)
    assert ok.success and is_valid(g, ok.coloring, chi)
    assert not backtracking(g, chi - 1, seed=1, **opts).success


@pytest.mark.parametrize("seed", range(15))
def test_matches_brute_force(seed):
    g = erdos_renyi(8, 0.5, seed)
    for k in (2, 3, 4):
        expected = brute_force_colorable(g, k)
        for opts in VARIANTS:
            r = backtracking(g, k, seed=seed, **opts)
            assert r.success == expected, (k, opts)
            if r.success:
                assert is_valid(g, r.coloring, k)


@pytest.mark.parametrize("seed", range(5))
def test_welsh_powell_valid(seed):
    g = erdos_renyi(60, 0.2, seed)
    r = welsh_powell(g)
    assert is_valid(g, r.coloring) and r.k == colors_used(r.coloring)


def test_planar_is_4_colorable():
    g = random_planar(80, seed=0)
    assert backtracking(g, 4, ordering="mrv", forward_checking=True).success


def test_minimize_colors_petersen():
    out = minimize_colors(petersen_graph(), ordering="mrv", forward_checking=True)
    assert out["best"].colors_used == 3 and out["chromatic_number_proven"]


def test_limit_and_steps():
    g = erdos_renyi_avg_degree(120, 4.7, seed=3)
    r = backtracking(g, 3, ordering="natural", max_nodes=500)
    assert r.timed_out or r.success
    steps = []
    backtracking(cycle_graph(5), 3, on_step=steps.append)
    assert steps[-1].kind == "done" and any(s.kind == "assign" for s in steps)


def test_save_load(tmp_path):
    g = random_planar(20, seed=2)
    g.save(tmp_path / "g.json")
    h = Graph.load(tmp_path / "g.json")
    assert h.edges == g.edges and h.pos == g.pos
