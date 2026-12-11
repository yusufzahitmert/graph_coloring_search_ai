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
    assert app.replay.i == 5
    key(app, pygame.K_LEFT)
    assert app.replay.i == 4
    key(app, pygame.K_PLUS)
    key(app, pygame.K_SPACE)
    assert app.playing
    frames(app, 10)
    assert app.replay.i > 4
    key(app, pygame.K_END)
    assert app.replay.at_end
    assert app.replay.coloring == app.result.coloring
    frames(app)
    key(app, pygame.K_r)
    assert app.replay.i == 0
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
