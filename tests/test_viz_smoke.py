"""Test de fumée de l'interface Pygame, sans écran (SDL_VIDEODRIVER=dummy)."""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402
import pytest  # noqa: E402

from viz.algorithms import ALGORITHMS, MAX_NODES  # noqa: E402
from viz.app import HEIGHT, WIDTH, App  # noqa: E402


@pytest.fixture
def app():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    yield App(screen)
    pygame.quit()


def key(app, k):
    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""))


def click(app, pos, button=1):
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button))


def frames(app, count=3, dt=1 / 30):
    for _ in range(count):
        app.update(dt)
        app.draw()


def test_replay_controls(app):
    frames(app)
    for _ in range(5):
        key(app, pygame.K_RIGHT)
    assert app.replay.pos == 5
    assert app.replay.i == 5          # backtracking : une étape = un événement
    key(app, pygame.K_LEFT)
    assert app.replay.pos == 4
    key(app, pygame.K_PLUS)
    key(app, pygame.K_SPACE)
    assert app.playing
    frames(app, 10)
    assert app.replay.pos > 4
    key(app, pygame.K_END)
    assert app.replay.at_end
    assert app.replay.coloring == app.result.coloring
    frames(app)
    key(app, pygame.K_r)
    assert app.replay.pos == 0
    frames(app)


def test_every_algorithm_option_and_graph_kind(app):
    for kind in ("erdos_renyi", "planar", "petersen"):
        app.kind = kind
        app.new_graph()
        for algo, spec in ALGORITHMS.items():
            app.algo = algo
            app.run_algorithm()
            for name, values in spec.options.items():
                for _ in values:
                    app.next_option(name)
                    app.replay.seek(len(app.replay) // 2)
                    frames(app, 2)
            app.go_end()
            frames(app, 2)


def test_limit_is_reported(app):
    app.n, app.avg_degree, app.k = 120, 4.0, 3
    app.options["backtracking"].update(ordering="natural", forward_checking=False)
    app.new_graph()
    assert app.result.timed_out and app.result.nodes == MAX_NODES
    app.go_end()
    frames(app, 2)


def test_backtrack_flash(app):
    app.kind = "petersen"
    app.k = 2                     # χ(Petersen) = 3 : il y aura forcément des retours arrière
    app.options["backtracking"].update(ordering="natural", forward_checking=True)
    app.new_graph()
    while app.replay.forward():
        app._after_move()
        if app.flash_vertex is not None:
            break
    assert app.replay.last_step.kind == "unassign"
    frames(app, 2, dt=0.01)


def test_game_mode(app):
    key(app, pygame.K_j)
    assert app.mode == "jeu"
    x, y = app.pts[0]
    click(app, (x, y))
    click(app, (x, y))
    assert app.user_coloring[0] == 1
    click(app, (x, y), button=3)
    assert app.user_coloring[0] is None
    # coloration correcte recopiée depuis le backtracking puis comparaison
    app.user_coloring = list(app.result.coloring) if app.result.success else app.user_coloring
    key(app, pygame.K_c)
    assert app.comparison is not None and len(app.comparison) == 1 + len(ALGORITHMS)
    frames(app)
    # tous les boutons du panneau doivent pouvoir être cliqués sans erreur
    from viz.widgets import Button, Choice, Stepper
    for widget in list(app.widgets):
        if isinstance(widget, Button):
            rects = [widget.rect]
        elif isinstance(widget, Choice):
            rects = [widget.button.rect]
        else:
            assert isinstance(widget, Stepper)
            rects = [widget.plus.rect, widget.minus.rect]
        for rect in rects:
            click(app, rect.center)
            frames(app, 1)


def test_comparison_reports_proven_impossibility(app):
    app.kind, app.k = "petersen", 2          # χ(Petersen) = 3 : aucune 2-coloration
    app.new_graph()
    app.set_mode("jeu")
    app.compare()
    rows = {name: (status, used, conflicts) for name, status, used, conflicts in app.comparison}
    assert rows["Backtracking"] == ("impossible (prouvé)", "—", "—")
    assert rows["Welsh–Powell"] == ("non", "3", "0")   # 3 couleurs > k = 2, mais sans conflit
    assert rows["Vous"] == ("non", "0", "0")
    frames(app)


@pytest.mark.parametrize("algo,metric_keys", [("hill_climbing", ["f", "restart"]),
                                               ("simulated_annealing", ["f", "T"])])
def test_local_search_replay(app, algo, metric_keys):
    app.n, app.avg_degree, app.k = 40, 4.5, 3
    app.algo = algo
    app.new_graph()
    spec = ALGORITHMS[algo]
    assert not spec.complete and [key for _, key, _ in spec.metrics] == metric_keys
    rp = app.replay
    frames(app)                                    # étape 0 : rien de coloré, f = « — »
    assert app.series_for("f")[rp.i] is None
    key(app, pygame.K_RIGHT)                       # UNE touche : toute la coloration initiale
    assert rp.pos == 1 and rp.current_event.kind == "restart"
    assert None not in rp.coloring
    assert app.series_for("f")[rp.i] == rp.current_event.info["f"]
    # la courbe commence à la valeur initiale de f (rien n'est tracé pour l'étape 0)
    curve = app.logical_series_for("f")
    assert curve[0] is None and curve[1] == rp.current_event.info["f"]
    assert None not in curve[1:]
    for p in range(1, rp.n_steps + 1, max(1, rp.n_steps // 50)):   # f du panneau = « Conflits »
        rp.goto(p)
        assert app.series_for("f")[rp.i] == len(rp.conflict_edges(app.graph))
    rp.goto(rp.n_steps // 2)
    frames(app)
    key(app, pygame.K_LEFT)
    frames(app)
    for name, values in spec.options.items():     # toutes les options
        for _ in values:
            app.next_option(name)
            app.go_end()
            frames(app, 1)
    assert "prouvé :" not in app.final_status()[0]   # jamais « échec prouvé »
    app.set_mode("jeu")
    app.compare()
    assert len(app.comparison) == 1 + len(ALGORITHMS)
    assert all(status != "impossible (prouvé)" for name, status, _, _ in app.comparison
               if name in ("Escalade", "Recuit simulé"))
    frames(app)


def test_hill_climbing_restart_is_shown(app):
    app.n, app.avg_degree, app.k = 60, 4.7, 3
    app.algo = "hill_climbing"
    app.options["hill_climbing"].update(restarts=10, max_sideways=0)
    app.new_graph()
    rp = app.replay
    while not rp.at_end:                           # touche → jusqu'à la 1re reprise
        key(app, pygame.K_RIGHT)
        if rp.current_event.kind == "restart" and rp.current_event.info["restart"] > 0:
            break
    assert rp.info_at("restart") == 1
    # la nouvelle coloration est posée d'un seul coup : f annoncé = f affiché
    f_new = rp.current_event.info["f"]
    assert app.series_for("f")[rp.i] == len(rp.conflict_edges(app.graph)) == f_new
    frames(app)
    before = rp.pos
    key(app, pygame.K_LEFT)                        # une touche annule toute la reprise
    assert rp.pos == before - 1 and rp.current_event.kind != "restart"
    key(app, pygame.K_RIGHT)
    assert rp.pos == before and app.series_for("f")[rp.i] == f_new
    key(app, pygame.K_RIGHT)                       # puis un vrai mouvement, qui fait baisser f
    assert rp.current_event.kind == "move" and app.series_for("f")[rp.i] < f_new
    # k = 2 sur un graphe avec des triangles : la recherche locale échoue sans preuve
    app.k = 2
    app.options["hill_climbing"].update(restarts=0)
    app.run_algorithm()
    assert not app.result.success and not app.result.timed_out
    assert app.final_status()[0] == "non trouvé (pas une preuve)"
