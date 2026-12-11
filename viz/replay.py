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

Subtilité du forward checking : le backtracking émet un événement 'domain'
quand il RETIRE une couleur d'un domaine, mais n'émet rien quand il la
REMET lors du retour arrière. On reconstitue donc cette restauration :
chaque 'assign' ouvre un « cadre » sur une pile, les 'domain' qui suivent y
sont notés, et le 'unassign' correspondant (ordre LIFO de la DFS) ferme le
cadre en remettant ces couleurs dans les domaines.
"""
from core import colors_used, conflict_edges


class Replay:
    def __init__(self, n, k, steps, track_domains=False):
        self.n = n
        self.k = k
        self.steps = list(steps)
        self.track_domains = track_domains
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

    # ------------------------------------------------------------ informations dérivées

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


# ------------------------------------------------------------------ texte

def describe(step, limit_hit=False):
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
        return "Déplacement : le sommet %d passe à la couleur %d." % (v, shown)
    if step.kind == "done":
        if step.info.get("timed_out") or limit_hit:
            return "Arrêt : limite atteinte avant la fin (échec non prouvé)."
        if step.info.get("success"):
            return "Terminé : coloration valide trouvée."
        return "Terminé : aucune coloration possible avec ces k couleurs (échec prouvé)."
    return "Événement « %s »." % step.kind
