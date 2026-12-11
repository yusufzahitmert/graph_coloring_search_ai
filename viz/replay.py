"""Rejeu pas à pas des événements (Step) émis par un algorithme.

Ce module est INDÉPENDANT de Pygame : il ne fait que maintenir l'état
(coloration, domaines, compteurs) à l'étape i, et permet d'avancer ET de
reculer d'une étape.

Principe :
  - on exécute l'algorithme UNE seule fois en enregistrant les événements :
        steps = [];  algo(..., on_step=steps.append)
  - Replay(n, k, steps) part de l'état initial (rien n'est coloré) ;
  - forward() applique l'événement i et mémorise de quoi l'annuler ;
  - backward() annule le dernier événement appliqué (événement « inverse »).

Étapes « logiques » : l'interface n'avance pas forcément événement par
événement. En recherche locale, un 'restart' est suivi de la pose de la
nouvelle coloration, sommet par sommet (une série de 'move') ; ces événements
forment UNE seule étape logique (voir group_steps). Les méthodes pos, n_steps,
step_forward(), step_backward() et goto() travaillent sur ces étapes ; i,
forward(), backward() et seek() restent au niveau des événements.

Subtilité du forward checking : le backtracking émet un événement 'domain'
quand il RETIRE une couleur d'un domaine, mais n'émet rien quand il la
REMET lors du retour arrière. On reconstitue donc cette restauration :
chaque 'assign' ouvre un « cadre » sur une pile, les 'domain' qui suivent y
sont notés, et le 'unassign' correspondant (ordre LIFO de la DFS) ferme le
cadre en remettant ces couleurs dans les domaines.
"""
from bisect import bisect_right

from core import colors_used, conflict_edges


class Replay:
    def __init__(self, n, k, steps, track_domains=False):
        self.n = n
        self.k = k
        self.steps = list(steps)
        self.track_domains = track_domains
        self._series = {}                   # cache de info_series, par clé
        self.bounds = group_steps(self.steps)   # frontières des étapes logiques
        self.reset()

    # ------------------------------------------------------------ navigation

    def reset(self):
        """Retour à l'état initial (étape 0)."""
        self.i = 0                          # nombre d'événements déjà appliqués
        self.coloring = [None] * self.n
        self.domains = ([set(range(self.k)) for _ in range(self.n)]
                        if self.track_domains else None)
        self.frames = []                    # pile : couleurs retirées par chaque affectation active
        self.nodes = 0                      # affectations essayées
        self.backtracks = 0                 # retours arrière
        self._undo = []                     # une entrée par événement appliqué

    def __len__(self):
        return len(self.steps)

    @property
    def at_start(self):
        return self.i == 0

    @property
    def at_end(self):
        return self.i >= len(self.steps)

    @property
    def last_step(self):
        """Dernier événement appliqué (None à l'étape 0)."""
        return self.steps[self.i - 1] if self.i else None

    def forward(self):
        if self.at_end:
            return False
        self._undo.append(self._apply(self.steps[self.i]))
        self.i += 1
        return True

    def backward(self):
        if self.at_start:
            return False
        self.i -= 1
        self._revert(self.steps[self.i], self._undo.pop())
        return True

    def seek(self, j):
        """Aller directement à l'étape j (0 <= j <= len)."""
        j = max(0, min(j, len(self.steps)))
        if j == 0:
            self.reset()
            return
        while self.i < j:
            self.forward()
        while self.i > j:
            self.backward()

    # ------------------------------------------------------------ étapes logiques

    @property
    def n_steps(self):
        """Nombre d'étapes logiques."""
        return len(self.bounds) - 1

    @property
    def pos(self):
        """Étape logique courante : la dernière frontière atteinte (0..n_steps)."""
        return bisect_right(self.bounds, self.i) - 1

    @property
    def current_event(self):
        """Événement qui résume l'étape logique courante : le PREMIER de l'étape
        (le 'restart' pour une reprise, l'événement lui-même sinon). None à l'étape 0."""
        p = self.pos
        return self.steps[self.bounds[p - 1]] if p > 0 else None

    def goto(self, p):
        """Aller à l'étape logique p (bornée à 0..n_steps)."""
        self.seek(self.bounds[max(0, min(p, self.n_steps))])

    def step_forward(self):
        if self.pos >= self.n_steps:
            return False
        self.goto(self.pos + 1)
        return True

    def step_backward(self):
        p = self.pos
        if self.i > self.bounds[p]:          # au milieu d'une étape : revenir à son début
            self.seek(self.bounds[p])
            return True
        if p == 0:
            return False
        self.goto(p - 1)
        return True

    # ------------------------------------------------------------ informations dérivées

    def series(self, key):
        """Valeur de info[key] à chaque étape (voir info_series), calculée une seule fois."""
        if key not in self._series:
            self._series[key] = info_series(self.steps, key)
        return self._series[key]

    def info_at(self, key):
        """Dernière valeur de info[key] connue à l'étape courante (None si aucune)."""
        return self.series(key)[self.i]

    @property
    def depth(self):
        """Profondeur dans l'arbre de recherche = nombre d'affectations actives."""
        return len(self.frames)

    def colors_used(self):
        return colors_used(self.coloring)

    def conflict_edges(self, graph):
        return conflict_edges(graph, self.coloring)

    def empty_domains(self):
        """Sommets non colorés dont le domaine est vide (échec détecté par le FC)."""
        if self.domains is None:
            return []
        return [v for v in range(self.n)
                if self.coloring[v] is None and not self.domains[v]]

    # ------------------------------------------------------------ application / annulation

    def _apply(self, s):
        """Applique l'événement s et renvoie ce qu'il faut pour l'annuler."""
        v, c = s.vertex, s.color
        if s.kind == "assign":
            prev = self.coloring[v]
            self.coloring[v] = c
            self.frames.append([])
            self.nodes += 1
            return prev
        if s.kind == "unassign":
            prev = self.coloring[v]
            self.coloring[v] = None
            frame = self.frames.pop() if self.frames else []
            if self.domains is not None:
                for u, col in frame:            # restauration implicite du forward checking
                    self.domains[u].add(col)
            self.backtracks += 1
            return prev, frame
        if s.kind == "domain":
            if self.domains is None or c not in self.domains[v]:
                return False, False
            self.domains[v].discard(c)
            if self.frames:
                self.frames[-1].append((v, c))
                return True, True
            return True, False
        if s.kind == "move":                    # recherche locale : changement de couleur
            prev = self.coloring[v]
            self.coloring[v] = c
            return prev
        return None                             # 'prune', 'done', types inconnus : rien à changer

    def _revert(self, s, rec):
        v, c = s.vertex, s.color
        if s.kind == "assign":
            self.frames.pop()
            self.coloring[v] = rec
            self.nodes -= 1
        elif s.kind == "unassign":
            prev, frame = rec
            if self.domains is not None:
                for u, col in frame:
                    self.domains[u].discard(col)
            self.frames.append(frame)
            self.coloring[v] = prev
            self.backtracks -= 1
        elif s.kind == "domain":
            removed, in_frame = rec
            if removed:
                self.domains[v].add(c)
            if in_frame:
                self.frames[-1].pop()
        elif s.kind == "move":
            self.coloring[v] = rec


def group_steps(steps):
    """Frontières des étapes logiques : liste croissante d'indices d'événements,
    de 0 à len(steps) ; l'étape logique j regroupe steps[bounds[j]:bounds[j+1]].

    Chaque événement est une étape, SAUF un 'restart' (recherche locale) suivi des
    'move' qui posent la nouvelle coloration : le module core les marque avec
    info['paint'] = True, et ils forment avec le 'restart' une seule étape. Un 'move'
    sans cette marque est un vrai mouvement de l'algorithme, donc sa propre étape."""
    bounds = [0]
    i, n = 0, len(steps)
    while i < n:
        j = i + 1
        if steps[i].kind == "restart":
            while j < n and steps[j].kind == "move" and steps[j].info.get("paint"):
                j += 1
        bounds.append(j)
        i = j
    return bounds


def colored_series(n, steps):
    """Nombre de sommets colorés après chaque préfixe d'événements (longueur len + 1)."""
    coloring = [None] * n
    count, out = 0, [0]
    for s in steps:
        if s.kind in ("assign", "unassign", "move"):
            new = None if s.kind == "unassign" else s.color
            count += (new is not None) - (coloring[s.vertex] is not None)
            coloring[s.vertex] = new
        out.append(count)
    return out


def info_series(steps, key):
    """Liste de longueur len(steps) + 1 : l'élément i est la dernière valeur de
    info[key] parmi steps[:i] (None tant qu'aucun événement ne l'a fournie).
    Sert pour f (conflits), T (température) et le numéro de reprise de la
    recherche locale : on lit la valeur de l'étape i, en avançant comme en reculant.
    'done' est ignoré : son f est celui de la MEILLEURE coloration rencontrée, alors que
    l'écran montre l'état courant (les deux diffèrent si la recherche a échoué)."""
    out, value = [None], None
    for s in steps:
        if s.kind != "done" and key in s.info:
            value = s.info[key]
        out.append(value)
    return out


def conflict_series(graph, steps):
    """Liste de longueur len(steps) + 1 : l'élément i est f = num_conflicts(graph, c_i),
    où c_i est la coloration du rejeu après i événements. Calculée de façon
    incrémentale (seuls les voisins du sommet modifié comptent) : O(événements × degré).
    Contrairement au f de Step.info, elle suit exactement ce que montre l'écran, y
    compris pendant une reprise, où la nouvelle coloration est posée sommet par sommet."""
    coloring = [None] * graph.n
    f, out = 0, [0]
    for s in steps:
        if s.kind in ("assign", "unassign", "move"):      # mêmes types que Replay._apply
            v = s.vertex
            old, new = coloring[v], (None if s.kind == "unassign" else s.color)
            if old != new:
                for u in graph.adj[v]:
                    cu = coloring[u]
                    if cu is not None:
                        f += (cu == new) - (cu == old)
                coloring[v] = new
        out.append(f)
    return out


# ------------------------------------------------------------------ texte

def _local_info(info):
    # f n'est pas repris ici : pendant une reprise, le f de l'événement est celui de la
    # coloration finale, pas celui de l'écran ; le panneau affiche le f exact.
    return " (T = %.3f)" % info["T"] if "T" in info else ""


def describe(step, limit_hit=False, complete=True):
    """complete=False (recherche locale) : un échec n'est pas une preuve."""
    """Explication en français d'un événement (couleurs affichées de 1 à k)."""
    if step is None:
        return "État initial : aucun sommet n'est coloré."
    v, c = step.vertex, step.color
    shown = None if c is None else c + 1
    if step.kind == "assign":
        depth = step.info.get("depth")      # nombre de sommets déjà colorés avant celui-ci
        extra = "" if depth is None else " (profondeur %d)" % (depth + 1)
        return "Affectation : le sommet %d reçoit la couleur %d%s." % (v, shown, extra)
    if step.kind == "unassign":
        return "Retour arrière : le sommet %d perd la couleur %d." % (v, shown)
    if step.kind == "domain":
        return ("Forward checking : la couleur %d est retirée du domaine du sommet %d."
                % (shown, v))
    if step.kind == "prune":
        return ("Domaine vide : le sommet %d n'a plus aucune couleur possible "
                ": échec, retour arrière." % v)
    if step.kind == "move":
        return "Déplacement : le sommet %d passe à la couleur %d%s." % (
            v, shown, _local_info(step.info))
    if step.kind == "restart":
        f = step.info.get("f")
        cost = "" if f is None else " (f = %d conflits une fois posée)" % f
        if not step.info.get("restart"):
            return ("Départ : coloration aléatoire complète%s ; les sommets reçoivent "
                    "leur couleur initiale." % cost)
        return ("Reprise aléatoire n° %d : bloqué dans un minimum local, on repart d'une "
                "nouvelle coloration aléatoire%s." % (step.info["restart"], cost))
    if step.kind == "done":
        if step.info.get("timed_out") or limit_hit:
            return "Arrêt : limite atteinte avant la fin (échec non prouvé)."
        if step.info.get("success"):
            return "Terminé : coloration valide trouvée."
        if not complete:
            return ("Terminé : aucune coloration valide trouvée. Recherche locale "
                    "incomplète : cet échec ne prouve rien.")
        return "Terminé : aucune coloration possible avec ces k couleurs (échec prouvé)."
    return "Événement « %s »." % step.kind
