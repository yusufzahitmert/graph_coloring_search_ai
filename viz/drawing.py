"""Fonctions de dessin Pygame : thème, palette, texte et graphe."""
import colorsys
import math

import pygame

THEME = {
    "bg": (24, 26, 32),
    "graph_bg": (32, 35, 43),
    "panel": (40, 43, 52),
    "border": (70, 74, 86),
    "text": (230, 232, 238),
    "text_dim": (130, 134, 146),
    "title": (255, 214, 102),
    "button": (60, 64, 78),
    "button_hover": (78, 84, 102),
    "button_active": (52, 110, 170),
    "button_off": (46, 48, 56),
    "edge": (95, 100, 115),
    "conflict": (235, 64, 64),
    "uncolored": (150, 150, 155),
    "current": (255, 214, 102),
    "flash": (255, 255, 255),
    "ok": (110, 200, 120),
    "warn": (255, 120, 90),
}

# Couleurs 1..12 bien distinctes ; au-delà, couleurs générées.
PALETTE = [
    (230, 85, 85), (80, 150, 240), (90, 200, 110), (245, 190, 60),
    (175, 110, 230), (60, 205, 205), (240, 130, 200), (165, 120, 75),
    (200, 230, 90), (255, 150, 70), (120, 120, 240), (40, 140, 110),
]


def color_rgb(c):
    """Couleur d'affichage de la couleur c (0..k-1), gris si None."""
    if c is None:
        return THEME["uncolored"]
    if c < len(PALETTE):
        return PALETTE[c]
    r, g, b = colorsys.hsv_to_rgb((c * 0.618) % 1.0, 0.6, 0.9)
    return int(r * 255), int(g * 255), int(b * 255)


def draw_text(surf, text, font, color, pos, anchor="topleft"):
    img = font.render(str(text), True, color)
    rect = img.get_rect(**{anchor: pos})
    surf.blit(img, rect)
    return rect


def wrap_text(text, font, width):
    """Découpe text en lignes ne dépassant pas width pixels."""
    lines, line = [], ""
    for word in text.split():
        trial = word if not line else line + " " + word
        if font.size(trial)[0] <= width:
            line = trial
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def vertex_radius(n):
    return int(max(6, min(18, 140 / math.sqrt(max(n, 1)))))


def to_screen(points01, rect, margins=(50, 80, 50, 90)):
    """Convertit des positions dans [0, 1]² en pixels à l'intérieur de rect.
    margins = (gauche, haut, droite, bas) : place pour les textes en haut et en bas.
    L'étirement est affine : un dessin planaire reste planaire."""
    left, top, right, bottom = margins
    w = rect.width - left - right
    h = rect.height - top - bottom
    return [(int(rect.x + left + x * w), int(rect.y + top + y * h)) for x, y in points01]


def draw_graph(surf, graph, pts, coloring, *, font, domains=None, conflicts=(),
               current=None, flash=None, empty_domains=()):
    """Dessine le graphe.
    pts           positions écran des sommets
    coloring      couleur de chaque sommet (None = non coloré, gris)
    domains       si fourni (forward checking) : couleurs restantes en petits points
    conflicts     arêtes en conflit (rouges et épaisses)
    current       sommet en cours de traitement (anneau jaune)
    flash         sommet qui clignote (retour arrière)
    empty_domains sommets dont le domaine est vide (cadre rouge)
    """
    r = vertex_radius(graph.n)
    for u, v in graph.edges:
        pygame.draw.line(surf, THEME["edge"], pts[u], pts[v], 1)
    for u, v in conflicts:
        pygame.draw.line(surf, THEME["conflict"], pts[u], pts[v], 5)

    empty = set(empty_domains)
    show_labels = r >= 10
    for v in range(graph.n):
        x, y = pts[v]
        if v == current:
            pygame.draw.circle(surf, THEME["current"], (x, y), r + 7)
            pygame.draw.circle(surf, THEME["graph_bg"], (x, y), r + 3)
        if v in empty:
            box = pygame.Rect(0, 0, 2 * r + 12, 2 * r + 12)
            box.center = (x, y)
            pygame.draw.rect(surf, THEME["conflict"], box, 3, border_radius=4)
        pygame.draw.circle(surf, color_rgb(coloring[v]), (x, y), r)
        pygame.draw.circle(surf, (20, 20, 24), (x, y), r, 1)
        if show_labels:
            dark = coloring[v] is not None and sum(color_rgb(coloring[v])) > 450
            draw_text(surf, v, font, (20, 20, 24) if dark else (250, 250, 250), (x, y),
                      anchor="center")
        if domains is not None and coloring[v] is None:
            _draw_domain(surf, (x, y), r, domains[v])

    if flash is not None:
        x, y = pts[flash]
        pygame.draw.circle(surf, THEME["flash"], (x, y), r + 10, 4)
        pygame.draw.circle(surf, THEME["conflict"], (x, y), r + 15, 2)


def _draw_domain(surf, center, r, domain):
    """Petits points au-dessus à droite du sommet : un point par couleur restante."""
    dot = max(2, r // 4)
    x0 = center[0] + r - dot
    y0 = center[1] - r - dot - 1
    for i, c in enumerate(sorted(domain)):
        pos = (x0 + i * (2 * dot + 1), y0)
        pygame.draw.circle(surf, color_rgb(c), pos, dot)
        pygame.draw.circle(surf, (15, 15, 18), pos, dot, 1)


def vertex_at(pts, pos, n):
    """Sommet sous la souris (ou None)."""
    r = vertex_radius(n) + 4
    best, best_d = None, r * r
    for v, (x, y) in enumerate(pts):
        d = (x - pos[0]) ** 2 + (y - pos[1]) ** 2
        if d <= best_d:
            best, best_d = v, d
    return best


def draw_curves(surf, rect, curves, n_steps, upto, font):
    """Petit graphique : chaque courbe est une liste de valeurs par étape (None = inconnue).
    curves = [(valeurs, couleur, libellé)] ; l'axe x couvre tout le rejeu (0..n_steps),
    on ne trace que jusqu'à l'étape courante `upto`. Chaque courbe a sa propre échelle
    (de 0 à son maximum), indiquée dans la légende."""
    pygame.draw.rect(surf, THEME["graph_bg"], rect, border_radius=4)
    pygame.draw.rect(surf, THEME["border"], rect, 1, border_radius=4)
    inner = rect.inflate(-8, -8)
    x_text = rect.x + 4
    for values, color, label in curves:
        known = [v for v in values if v is not None]
        top = max(known) if known else 0
        top = top if top > 0 else 1
        points = []
        for px in range(inner.width + 1):
            i = round(px * n_steps / inner.width) if inner.width else 0
            if i > upto:
                break
            v = values[i]
            if v is not None:
                points.append((inner.x + px, inner.bottom - int(v / top * inner.height)))
        if n_steps and values[upto] is not None:       # toujours finir sur l'étape courante
            points.append((inner.x + int(upto * inner.width / n_steps),
                           inner.bottom - int(values[upto] / top * inner.height)))
        if len(points) >= 2:
            pygame.draw.lines(surf, color, False, points, 2)
        legend = "%s (max %s)" % (label, ("%g" % round(top, 3)))
        r = draw_text(surf, legend, font, color, (x_text, rect.bottom + 3))
        x_text = r.right + 14
