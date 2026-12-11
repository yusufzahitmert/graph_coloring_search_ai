"""Registre des algorithmes proposés dans la visualisation (indépendant de Pygame).

Chaque entrée de ALGORITHMS décrit un algorithme qui respecte l'interface
commune du module core : il renvoie un Result et appelle on_step(Step).

Pour ajouter un algorithme, il suffit d'écrire une fonction d'adaptation
run(graph, k, options, on_step, max_nodes, seed) -> Result et une entrée dans
le dictionnaire (voir « Escalade » et « Recuit simulé » plus bas) : options
proposées, complete (un échec est-il une preuve ?), metrics et curves (valeurs
lues dans Step.info, affichées dans le panneau et tracées en courbe).

L'interface (choix, options, rejeu, comparaison) s'adapte automatiquement.
Le rejeu gère 'assign', 'unassign', 'domain', 'prune', 'move', 'restart' et
'done' ; les types inconnus sont simplement affichés.
"""
from dataclasses import dataclass, field

from core import backtracking, hill_climbing, simulated_annealing, welsh_powell

# Nombre maximal d'affectations (backtracking) ou d'itérations (recherche locale)
# enregistrées pour le rejeu : au-delà, l'algorithme est interrompu
# (Result.timed_out = True) et l'écran le signale clairement.
MAX_NODES = 20_000

F_KEY = "f"     # f(c) = nombre de conflits, calculé sur la coloration affichée


@dataclass
class AlgoSpec:
    label: str                              # nom affiché
    run: callable                           # run(graph, k, options, on_step, max_nodes, seed) -> Result
    uses_k: bool = True                     # False : l'algorithme choisit lui-même le nombre de couleurs
    options: dict = field(default_factory=dict)        # nom -> valeurs possibles (la 1re = défaut)
    option_labels: dict = field(default_factory=dict)  # nom -> libellé affiché
    tracks_domains: callable = lambda options: False   # afficher les domaines (forward checking) ?
    has_depth: bool = False                 # la notion de profondeur a-t-elle un sens ?
    complete: bool = False                  # recherche complète : un échec sans limite PROUVE
                                            # qu'aucune k-coloration n'existe (faux pour la
                                            # recherche locale, qui peut échouer sans preuve)
    limit_unit: str = "affectations"        # ce que compte max_nodes, pour les messages
    # Lignes du panneau : (libellé, clé, format). La clé F_KEY = "f" est RECALCULÉE à
    # partir de la coloration du rejeu (num_conflicts) ; toute autre clé est lue dans
    # Step.info. Si la liste est vide, le panneau affiche profondeur / nœuds / retours.
    metrics: list = field(default_factory=list)
    # Courbes dessinées dans le panneau : (clé, libellé), mêmes clés que metrics.
    curves: list = field(default_factory=list)

    def default_options(self):
        return {name: values[0] for name, values in self.options.items()}


def _run_welsh_powell(graph, k, options, on_step, max_nodes, seed):
    return welsh_powell(graph, on_step=on_step)


def _run_backtracking(graph, k, options, on_step, max_nodes, seed):
    return backtracking(graph, k, ordering=options["ordering"],
                        forward_checking=options["forward_checking"],
                        seed=seed, max_nodes=max_nodes, on_step=on_step)


def _run_hill_climbing(graph, k, options, on_step, max_nodes, seed):
    return hill_climbing(graph, k, restarts=options["restarts"],
                         max_sideways=options["max_sideways"], seed=seed,
                         max_iters=max_nodes, on_step=on_step)


def _run_simulated_annealing(graph, k, options, on_step, max_nodes, seed):
    return simulated_annealing(graph, k, t0=options["t0"], alpha=options["alpha"], seed=seed,
                               max_iters=max_nodes, on_step=on_step)


ALGORITHMS = {
    "welsh_powell": AlgoSpec(
        label="Welsh–Powell", run=_run_welsh_powell, uses_k=False),
    "backtracking": AlgoSpec(
        label="Backtracking", run=_run_backtracking,
        options={"ordering": ["mrv", "degree", "natural", "random"],
                 "forward_checking": [True, False]},
        option_labels={"ordering": "Ordre", "forward_checking": "Forward checking"},
        tracks_domains=lambda options: options["forward_checking"],
        has_depth=True, complete=True),
    "hill_climbing": AlgoSpec(
        label="Escalade", run=_run_hill_climbing,
        options={"restarts": [50, 10, 0], "max_sideways": [0, 50, 200]},
        option_labels={"restarts": "Reprises", "max_sideways": "Mouvements de côté"},
        complete=False, limit_unit="itérations",
        metrics=[("f (conflits)", F_KEY, "%d"), ("Reprise n°", "restart", "%d")],
        curves=[(F_KEY, "f (conflits)")]),
    "simulated_annealing": AlgoSpec(
        label="Recuit simulé", run=_run_simulated_annealing,
        # α par défaut plus faible que dans core : en 20 000 itérations, T descend jusqu'à
        # T0·e⁻⁶ ≈ 0,0025·T0, donc on voit tout le refroidissement (0.99995 : T0·e⁻¹ seulement)
        options={"t0": [1.0, 2.0, 0.5], "alpha": [0.9997, 0.99995]},
        option_labels={"t0": "Température T0", "alpha": "α (refroidissement)"},
        complete=False, limit_unit="itérations",
        metrics=[("f (conflits)", F_KEY, "%d"), ("Température T", "T", "%.3f")],
        curves=[(F_KEY, "f (conflits)"), ("T", "T")]),
}


def format_option(value):
    if value is True:
        return "oui"
    if value is False:
        return "non"
    return str(value)


def record(key, graph, k, options, seed=0, max_nodes=MAX_NODES):
    """Exécute l'algorithme une fois et renvoie (Result, liste des Step)."""
    steps = []
    result = ALGORITHMS[key].run(graph, k, options, steps.append, max_nodes, seed)
    return result, steps
