"""Application Pygame : rejeu pas à pas des algorithmes de coloration + mode jeu.

Lancement depuis la racine du dépôt :  python -m viz
"""
import argparse

import pygame

from core import colors_used, conflict_edges, is_valid
from .algorithms import ALGORITHMS, F_KEY, MAX_NODES, format_option, record
from .drawing import (THEME, draw_curves, draw_graph, draw_text, to_screen, vertex_at,
                      wrap_text)
from .graphs import GRAPH_KINDS, layout, make_graph
from .replay import Replay, colored_series, conflict_series, describe
from .widgets import Button, Choice, Stepper

WIDTH, HEIGHT = 1280, 820
GRAPH_RECT = pygame.Rect(10, 10, 860, 724)
PROGRESS_RECT = pygame.Rect(10, 742, 860, 10)
CONTROLS_Y = 762
PANEL_RECT = pygame.Rect(880, 10, 390, 800)
SPEEDS = [1, 2, 4, 8, 15, 30, 60, 120, 250, 500, 1000, 2500, 5000]   # événements par seconde
FLASH_DURATION = 0.9                                                  # secondes


def fmt(x):
    """Entier avec séparateur de milliers à la française : 20 000."""
    return "{:,}".format(x).replace(",", " ")


class App:
    def __init__(self, screen):
        self.screen = screen
        self.font = pygame.font.Font(None, 21)
        self.small = pygame.font.Font(None, 18)
        self.big = pygame.font.Font(None, 30)
        self.label_font = pygame.font.Font(None, 17)

        # --- réglages du graphe
        self.kind = "erdos_renyi"
        self.n = 20
        self.avg_degree = 3.0
        self.seed = 0
        # --- réglages de l'algorithme
        self.algo = "backtracking"
        self.k = 3
        self.options = {key: spec.default_options() for key, spec in ALGORITHMS.items()}
        # --- rejeu
        self.speed_idx = 3
        self.playing = False
        self._acc = 0.0
        self.time = 0.0
        self.flash_vertex, self.flash_t0 = None, 0.0
        # --- mode jeu
        self.mode = "replay"
        self.user_coloring = []
        self.comparison = None

        self.running = True
        self.new_graph()

    # ================================================================ actions

    def new_graph(self):
        self.graph = make_graph(self.kind, self.n, self.avg_degree, self.seed)
        self.pts = to_screen(layout(self.graph), GRAPH_RECT)
        self.user_coloring = [None] * self.graph.n
        self.run_algorithm()

    def run_algorithm(self):
        """Exécute l'algorithme choisi une seule fois et prépare le rejeu de ses événements."""
        spec = ALGORITHMS[self.algo]
        options = self.options[self.algo]
        self.result, steps = record(self.algo, self.graph, self.k, options, seed=self.seed,
                                    max_nodes=MAX_NODES)
        k = self.k if spec.uses_k else max(1, self.result.k)
        self.replay = Replay(self.graph.n, k, steps, spec.tracks_domains(options))
        self._series_cache = {}      # séries calculées à la demande (voir series_for)
        self.playing = False
        self._acc = 0.0
        self.flash_vertex = None
        self.comparison = None
        self.build_widgets()

    def next_graph(self):          # touche G : nouveau tirage (graine suivante)
        self.seed += 1
        self.new_graph()

    def next_kind(self):
        keys = list(GRAPH_KINDS)
        self.kind = keys[(keys.index(self.kind) + 1) % len(keys)]
        self.new_graph()

    def change_n(self, d):
        base = self.n if d > 0 else self.n - 1
        step = 1 if base < 20 else 5 if base < 100 else 10
        self.n = max(5, min(200, self.n + d * step))
        self.new_graph()

    def change_degree(self, d):
        self.avg_degree = max(1.0, min(12.0, self.avg_degree + 0.5 * d))
        self.new_graph()

    def change_seed(self, d):
        self.seed = max(0, self.seed + d)
        self.new_graph()

    def change_k(self, d):
        self.k = max(1, min(12, self.k + d))
        self.user_coloring = [c if c is not None and c < self.k else None
                              for c in self.user_coloring]
        self.run_algorithm()

    def next_algo(self):
        keys = list(ALGORITHMS)
        self.algo = keys[(keys.index(self.algo) + 1) % len(keys)]
        self.run_algorithm()

    def next_option(self, name):
        values = ALGORITHMS[self.algo].options[name]
        current = self.options[self.algo][name]
        self.options[self.algo][name] = values[(values.index(current) + 1) % len(values)]
        self.run_algorithm()

    def set_mode(self, mode):
        self.mode = mode
        self.playing = False
        self.build_widgets()

    def toggle_play(self):
        if self.replay.at_end:
            self.replay.reset()
        self.playing = not self.playing
        self._acc = 0.0

    def step(self, d):
        self.playing = False
        moved = self.replay.step_forward() if d > 0 else self.replay.step_backward()
        if moved:
            self._after_move()

    def go_start(self):
        self.playing = False
        self.replay.reset()
        self.flash_vertex = None

    def go_end(self):
        self.playing = False
        self.replay.goto(self.replay.n_steps)
        self.flash_vertex = None

    def change_speed(self, d):
        self.speed_idx = max(0, min(len(SPEEDS) - 1, self.speed_idx + d))

    def _after_move(self):
        s = self.replay.current_event
        if s is not None and s.kind == "unassign":   # retour arrière : le sommet clignote
            self.flash_vertex, self.flash_t0 = s.vertex, self.time

    def compare(self):
        """Compare la coloration du joueur avec chaque algorithme enregistré (même k)."""
        user_valid = is_valid(self.graph, self.user_coloring, self.k)
        rows = [("Vous", "oui" if user_valid else "non", str(colors_used(self.user_coloring)),
                 str(len(conflict_edges(self.graph, self.user_coloring))))]
        for key, spec in ALGORITHMS.items():
            r, _ = record(key, self.graph, self.k, self.options[key], seed=self.seed,
                          max_nodes=MAX_NODES)
            used, conflicts = str(r.colors_used), str(r.conflicts)
            if r.success and r.colors_used <= self.k:     # Welsh–Powell : valide seulement si ≤ k
                status = "oui"
            elif r.timed_out:
                status = "limite"
            elif spec.complete and spec.uses_k:
                # recherche complète terminée sans solution : aucune k-coloration n'existe
                # (la coloration est vide : couleurs et conflits n'ont pas de sens)
                status, used, conflicts = "impossible (prouvé)", "—", "—"
            else:
                status = "non"
            rows.append((spec.label, status, used, conflicts))
        self.comparison = rows

    def series_for(self, key):
        """Valeur de `key` après chaque événement du rejeu (indice = replay.i).
        F_KEY : recalculée à partir de la coloration affichée (num_conflicts), donc
        toujours égale à « Conflits » ; None tant que la coloration n'est pas complète
        (f n'est défini que sur une coloration complète)."""
        if key not in self._series_cache:
            rp = self.replay
            if key == F_KEY:
                colored = colored_series(rp.n, rp.steps)
                self._series_cache[key] = [f if c == rp.n else None for f, c in
                                           zip(conflict_series(self.graph, rp.steps), colored)]
            else:
                self._series_cache[key] = rp.series(key)
        return self._series_cache[key]

    def logical_series_for(self, key):
        """Même chose, mais une valeur par étape LOGIQUE (pour la courbe)."""
        cache_key = ("logique", key)
        if cache_key not in self._series_cache:
            values = self.series_for(key)
            self._series_cache[cache_key] = [values[b] for b in self.replay.bounds]
        return self._series_cache[cache_key]

    def final_status(self):
        """Texte et couleur du résultat final de l'algorithme rejoué."""
        r = self.result
        if r.success:
            return "coloration valide", THEME["ok"]
        if r.timed_out:
            return "limite atteinte (non prouvé)", THEME["warn"]
        if ALGORITHMS[self.algo].complete:
            return "échec prouvé : pas de %d-coloration" % r.k, THEME["warn"]
        return "non trouvé (pas une preuve)", THEME["warn"]

    def clear_user(self):
        self.user_coloring = [None] * self.graph.n
        self.comparison = None

    # ================================================================ interface

    def build_widgets(self):
        spec = ALGORITHMS[self.algo]
        x, w = PANEL_RECT.x + 14, PANEL_RECT.width - 28
        self.widgets, self.headers = [], []
        y = PANEL_RECT.y + 50

        def header(text):
            nonlocal y
            self.headers.append((text, y))
            y += 24

        def row(widget, height=30):
            nonlocal y
            self.widgets.append(widget)
            y += height

        header("GRAPHE")
        row(Choice(x, y, w, "Type", lambda: GRAPH_KINDS[self.kind], self.next_kind))
        row(Stepper(x, y, w, "Sommets n", lambda: str(self.graph.n), self.change_n,
                    enabled=lambda: self.kind != "petersen"))
        if self.kind == "erdos_renyi":
            row(Stepper(x, y, w, "Degré moyen", lambda: "%.1f" % self.avg_degree,
                        self.change_degree))
        row(Stepper(x, y, w, "Graine (seed)", lambda: str(self.seed), self.change_seed,
                    enabled=lambda: self.kind != "petersen"))
        row(Button((x, y, w, 28), "Nouveau graphe (G)", self.next_graph,
                   enabled=lambda: self.kind != "petersen"), 38)

        header("ALGORITHME")
        row(Choice(x, y, w, "Algorithme", lambda: ALGORITHMS[self.algo].label, self.next_algo))
        row(Stepper(x, y, w, "Couleurs k",
                    lambda: str(self.k) if spec.uses_k or self.mode == "jeu" else "auto",
                    self.change_k, enabled=lambda: spec.uses_k or self.mode == "jeu"))
        for name in spec.options:
            row(Choice(x, y, w, spec.option_labels.get(name, name),
                       lambda name=name: format_option(self.options[self.algo][name]),
                       lambda name=name: self.next_option(name)))
        y += 8

        half = (w - 8) // 2
        self.widgets.append(Button((x, y, half, 28), "Rejeu (J)", lambda: self.set_mode("replay"),
                                   active=lambda: self.mode == "replay"))
        row(Button((x + half + 8, y, half, 28), "Mode jeu (J)", lambda: self.set_mode("jeu"),
                   active=lambda: self.mode == "jeu"), 40)

        self.info_y = y
        if self.mode == "jeu":
            header("MODE JEU")
            self.widgets.append(Button((x, y, half, 28), "Comparer (C)", self.compare))
            row(Button((x + half + 8, y, half, 28), "Effacer tout", self.clear_user), 36)
            self.info_y = y
        else:
            self._build_controls()

    def _build_controls(self):
        y, h = CONTROLS_Y, 34
        specs = [(100, "« Début", self.go_start, None),
                 (100, "‹ Préc.", lambda: self.step(-1), None),
                 (130, lambda: "Pause" if self.playing else "Lecture",
                  self.toggle_play, lambda: self.playing),
                 (100, "Suiv. ›", lambda: self.step(+1), None),
                 (100, "Fin »", self.go_end, None)]
        x = GRAPH_RECT.x
        for width, label, action, active in specs:
            self.widgets.append(Button((x, y, width, h), label, action, active=active or False))
            x += width + 6
        self.widgets.append(Stepper(x + 8, y + 4, GRAPH_RECT.right - x - 8, "Vitesse",
                                    lambda: "%s/s" % fmt(SPEEDS[self.speed_idx]),
                                    self.change_speed))

    # ================================================================ événements

    def handle_event(self, e):
        if e.type == pygame.QUIT:
            self.running = False
        elif e.type == pygame.KEYDOWN:
            self._handle_key(e)
        elif e.type == pygame.MOUSEBUTTONDOWN:
            for widget in list(self.widgets):
                if widget.handle(e):
                    return
            if self.mode == "jeu" and GRAPH_RECT.collidepoint(e.pos):
                self._click_vertex(e)
            elif self.mode == "replay" and e.button == 1 and \
                    PROGRESS_RECT.inflate(0, 10).collidepoint(e.pos):
                frac = (e.pos[0] - PROGRESS_RECT.x) / PROGRESS_RECT.width
                self.playing = False
                self.replay.goto(round(frac * self.replay.n_steps))

    def _handle_key(self, e):
        key = e.key
        if key == pygame.K_ESCAPE:
            self.running = False
        elif key == pygame.K_g:
            if self.kind != "petersen":
                self.next_graph()
        elif key == pygame.K_j:
            self.set_mode("jeu" if self.mode == "replay" else "replay")
        elif key == pygame.K_c and self.mode == "jeu":
            self.compare()
        elif self.mode == "replay":
            if key == pygame.K_SPACE:
                self.toggle_play()
            elif key == pygame.K_RIGHT:
                self.step(+1)
            elif key == pygame.K_LEFT:
                self.step(-1)
            elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.change_speed(+1)
            elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.change_speed(-1)
            elif key == pygame.K_r:
                self.go_start()
            elif key in (pygame.K_END, pygame.K_f):
                self.go_end()

    def _click_vertex(self, e):
        v = vertex_at(self.pts, e.pos, self.graph.n)
        if v is None:
            return
        if e.button == 1:            # couleur suivante, de 1 à k puis retour à 1
            c = self.user_coloring[v]
            self.user_coloring[v] = 0 if c is None else (c + 1) % self.k
        elif e.button == 3:          # clic droit : effacer
            self.user_coloring[v] = None
        self.comparison = None

    def update(self, dt):
        self.time += dt
        if self.mode != "replay" or not self.playing:
            return
        self._acc += dt * SPEEDS[self.speed_idx]
        count = int(self._acc)
        self._acc -= count
        moved = False
        for _ in range(count):
            if not self.replay.step_forward():
                break
            moved = True
            self._after_move()
        if self.replay.at_end:
            self.playing = False
        return moved

    # ================================================================ dessin

    def draw(self):
        s = self.screen
        s.fill(THEME["bg"])
        pygame.draw.rect(s, THEME["graph_bg"], GRAPH_RECT, border_radius=8)
        pygame.draw.rect(s, THEME["panel"], PANEL_RECT, border_radius=8)
        if self.mode == "replay":
            self._draw_replay_graph()
            self._draw_progress()
        else:
            self._draw_game_graph()
        self._draw_graph_caption()

        draw_text(s, "Coloration de graphe", self.big, THEME["title"],
                  (PANEL_RECT.x + 14, PANEL_RECT.y + 14))
        for text, y in self.headers:
            draw_text(s, text, self.small, THEME["text_dim"], (PANEL_RECT.x + 14, y + 4))
            pygame.draw.line(s, THEME["border"], (PANEL_RECT.x + 14, y + 19),
                             (PANEL_RECT.right - 14, y + 19))
        for widget in self.widgets:
            widget.draw(s, self.font)
        if self.mode == "replay":
            self._draw_replay_panel()
        else:
            self._draw_game_panel()

    def _flash_on(self):
        if self.flash_vertex is None:
            return None
        elapsed = self.time - self.flash_t0
        if elapsed > FLASH_DURATION:
            return None
        return self.flash_vertex if int(elapsed * 8) % 2 == 0 else None

    def _draw_replay_graph(self):
        rp = self.replay
        last = rp.current_event
        draw_graph(self.screen, self.graph, self.pts, rp.coloring, font=self.label_font,
                   domains=rp.domains, conflicts=rp.conflict_edges(self.graph),
                   current=last.vertex if last is not None else None,
                   flash=self._flash_on(), empty_domains=rp.empty_domains())
        if ALGORITHMS[self.algo].complete:
            legend = ("Anneau jaune : sommet concerné par l'événement   ·   clignotement : "
                      "retour arrière   ·   cadre rouge : domaine vide   ·   arête rouge : conflit")
        else:
            legend = ("Recherche locale : coloration complète, éventuellement invalide   ·   "
                      "anneau jaune : sommet qui change de couleur   ·   arête rouge : conflit "
                      "(f = nombre d'arêtes rouges)")
        if rp.domains is not None:
            legend += "   ·   petits points : couleurs encore possibles (forward checking)"
        keys = ("Raccourcis : Espace = lecture / pause   ·   flèches gauche / droite = pas "
                "arrière / avant   ·   + / − = vitesse   ·   R = début   ·   Fin ou F = fin   ·   "
                "G = nouveau graphe   ·   J = mode jeu   ·   Échap = quitter")
        self._draw_footer([(legend, THEME["text_dim"]), (keys, THEME["text"])])
        if self.result.timed_out:
            banner = pygame.Rect(GRAPH_RECT.x + 12, GRAPH_RECT.y + 34, GRAPH_RECT.width - 24, 26)
            pygame.draw.rect(self.screen, (90, 30, 30), banner, border_radius=5)
            draw_text(self.screen, "Limite de visualisation atteinte : l'algorithme a été "
                      "arrêté après %s %s (résultat non prouvé)."
                      % (fmt(MAX_NODES), ALGORITHMS[self.algo].limit_unit),
                      self.font, THEME["warn"], banner.center, anchor="center")

    def _draw_game_graph(self):
        hover = vertex_at(self.pts, pygame.mouse.get_pos(), self.graph.n) \
            if pygame.mouse.get_focused() else None
        draw_graph(self.screen, self.graph, self.pts, self.user_coloring, font=self.label_font,
                   conflicts=conflict_edges(self.graph, self.user_coloring), current=hover)
        self._draw_footer([
            ("Clic gauche sur un sommet : couleur suivante (1..%d)   ·   clic droit : effacer"
             % self.k, THEME["text"]),
            ("Arête rouge : conflit (deux voisins de même couleur)   ·   C = comparer   ·   "
             "J = retour au rejeu   ·   G = nouveau graphe", THEME["text_dim"])])

    def _draw_footer(self, paragraphs):
        """Textes d'aide en bas de la zone du graphe (le dernier paragraphe tout en bas)."""
        y = GRAPH_RECT.bottom - 8
        for text, color in reversed(paragraphs):
            for line in reversed(wrap_text(text, self.small, GRAPH_RECT.width - 24)):
                draw_text(self.screen, line, self.small, color, (GRAPH_RECT.x + 12, y),
                          anchor="bottomleft")
                y -= 17
            y -= 4

    def _draw_graph_caption(self):
        g = self.graph
        text = "%s   ·   n = %d   ·   m = %d   ·   degré moyen = %.2f" % (
            GRAPH_KINDS[self.kind], g.n, g.m, g.average_degree())
        if self.kind != "petersen":
            text += "   ·   graine = %d" % self.seed
        draw_text(self.screen, text, self.font, THEME["text"], (GRAPH_RECT.x + 12, GRAPH_RECT.y + 10))

    def _draw_progress(self):
        rp = self.replay
        pygame.draw.rect(self.screen, THEME["button"], PROGRESS_RECT, border_radius=4)
        if rp.n_steps:
            done = PROGRESS_RECT.copy()
            done.width = int(PROGRESS_RECT.width * rp.pos / rp.n_steps)
            pygame.draw.rect(self.screen, THEME["button_active"], done, border_radius=4)

    def _lines(self, x, y, rows, w):
        """Lignes « libellé ........ valeur » ; renvoie le y suivant."""
        for label, value, *color in rows:
            draw_text(self.screen, label, self.font, THEME["text_dim"], (x, y))
            draw_text(self.screen, value, self.font, color[0] if color else THEME["text"],
                      (x + w, y), anchor="topright")
            y += 20
        return y

    def _draw_replay_panel(self):
        rp, spec, r = self.replay, ALGORITHMS[self.algo], self.result
        x, w = PANEL_RECT.x + 14, PANEL_RECT.width - 28
        y = self.info_y
        draw_text(self.screen, "ÉTAT DU REJEU", self.small, THEME["text_dim"], (x, y + 4))
        pygame.draw.line(self.screen, THEME["border"], (x, y + 19), (x + w, y + 19))
        y += 26
        status = self.final_status()
        n_conf = len(rp.conflict_edges(self.graph))
        if spec.metrics:            # recherche locale : valeurs lues dans les événements
            specific = []
            for label, key, pattern in spec.metrics:
                value = self.series_for(key)[rp.i]
                specific.append((label, "—" if value is None else pattern % value))
        else:
            specific = [("Profondeur", str(rp.depth) if spec.has_depth else "—"),
                        ("Nœuds (affectations)", fmt(rp.nodes)),
                        ("Retours arrière", fmt(rp.backtracks))]
        y = self._lines(x, y, [
            ("Algorithme", r.algorithm),
            ("k", str(self.k) if spec.uses_k else "auto (%d couleurs)" % r.colors_used),
            ("Étape", "%s / %s" % (fmt(rp.pos), fmt(rp.n_steps))),
            *specific,
            ("Couleurs utilisées", str(rp.colors_used())),
            ("Conflits", str(n_conf), THEME["conflict"] if n_conf else THEME["text"]),
            ("Résultat final", *status),
        ], w)
        if spec.curves:
            y += 6
            colors = [THEME["conflict"], THEME["title"]]
            curves = [(self.logical_series_for(key), colors[i % len(colors)], label)
                      for i, (key, label) in enumerate(spec.curves)]
            draw_curves(self.screen, pygame.Rect(x, y, w, 58), curves, rp.n_steps, rp.pos,
                        self.small)
            y += 58 + 20
        y += 6
        draw_text(self.screen, "Dernier événement :", self.font, THEME["text_dim"], (x, y))
        y += 20
        for line in wrap_text(describe(rp.current_event, complete=spec.complete), self.font, w):
            draw_text(self.screen, line, self.font, THEME["title"], (x, y))
            y += 20
        if r.timed_out:
            y += 6
            msg = ("Limite de visualisation : %s %s au maximum. L'algorithme a été "
                   "interrompu ; son échec n'est pas prouvé." % (fmt(MAX_NODES), spec.limit_unit))
            lines = wrap_text(msg, self.small, w)
            # déjà annoncé par le bandeau rouge du graphe : on ne l'écrit ici que s'il tient
            if y + 18 * len(lines) <= PANEL_RECT.bottom - 6:
                for line in lines:
                    draw_text(self.screen, line, self.small, THEME["warn"], (x, y))
                    y += 18

    def _draw_game_panel(self):
        x, w = PANEL_RECT.x + 14, PANEL_RECT.width - 28
        user = self.user_coloring
        n_conf = len(conflict_edges(self.graph, user))
        valid = is_valid(self.graph, user, self.k)
        y = self._lines(x, self.info_y, [
            ("Sommets colorés", "%d / %d" % (sum(c is not None for c in user), self.graph.n)),
            ("Couleurs utilisées", "%d (k = %d)" % (colors_used(user), self.k)),
            ("Conflits", str(n_conf), THEME["conflict"] if n_conf else THEME["text"]),
            ("Coloration valide", "oui" if valid else "non",
             THEME["ok"] if valid else THEME["warn"]),
        ], w)
        if self.comparison is None:
            y += 10
            for line in wrap_text("Appuyez sur « Comparer » pour confronter votre coloration "
                                  "aux algorithmes (même graphe, même k).", self.small, w):
                draw_text(self.screen, line, self.small, THEME["text_dim"], (x, y))
                y += 18
            return
        y += 14
        draw_text(self.screen, "COMPARAISON", self.small, THEME["text_dim"], (x, y))
        y += 22
        cols = [x, x + 106, x + 254, x + 314]
        for i, title in enumerate(["", "Valide", "Couleurs", "Conflits"]):
            draw_text(self.screen, title, self.small, THEME["text_dim"], (cols[i], y))
        y += 20
        status_colors = {"oui": THEME["ok"], "impossible (prouvé)": THEME["title"]}
        for name, status, used, conflicts in self.comparison:
            values = [name, status, used, conflicts]
            has_conflicts = conflicts not in ("0", "—")
            colors = [THEME["text"], status_colors.get(status, THEME["warn"]), THEME["text"],
                      THEME["conflict"] if has_conflicts else THEME["text"]]
            for i in range(4):
                draw_text(self.screen, values[i], self.font, colors[i], (cols[i], y))
            y += 22
        y += 6
        notes = ("Welsh–Powell choisit lui-même son nombre de couleurs : il n'est « valide » "
                 "ici que s'il en utilise au plus k. Les autres algorithmes utilisent les "
                 "options choisies plus haut ; la recherche locale est incomplète : un "
                 "« non » de sa part ne prouve rien.")
        for line in wrap_text(notes, self.small, w):
            draw_text(self.screen, line, self.small, THEME["text_dim"], (x, y))
            y += 18


def main(argv=None):
    p = argparse.ArgumentParser(description="Visualisation de la coloration de graphe")
    p.add_argument("--frames", type=int, default=0,
                   help="quitter après N images (test sans écran)")
    p.add_argument("--screenshot", help="enregistrer la dernière image dans ce fichier")
    args = p.parse_args(argv)

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Coloration de graphe — visualisation pas à pas")
    pygame.key.set_repeat(300, 40)
    clock = pygame.time.Clock()
    app = App(screen)
    frame = 0
    while app.running:
        dt = clock.tick(60) / 1000
        for event in pygame.event.get():
            app.handle_event(event)
        app.update(dt)
        app.draw()
        pygame.display.flip()
        frame += 1
        if args.frames and frame >= args.frames:
            break
    if args.screenshot:
        pygame.image.save(screen, args.screenshot)
    pygame.quit()
