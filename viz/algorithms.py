"""Registre des algorithmes proposés dans la visualisation (indépendant de Pygame).

Chaque entrée de ALGORITHMS décrit un algorithme qui respecte l'interface
commune du module core : il renvoie un Result et appelle on_step(Step).

Pour ajouter un algorithme (par ex. la recherche locale), il suffit d'écrire
une fonction d'adaptation et une entrée dans le dictionnaire :

    def _run_hill_climbing(graph, k, options, on_step, max_nodes, seed):
        return hill_climbing(graph, k, restarts=options["restarts"], seed=seed,
                             max_iters=max_nodes, on_step=on_step)

    ALGORITHMS["escalade"] = AlgoSpec(
        label="Escalade", run=_run_hill_climbing,
        options={"restarts": [0, 5, 20]}, option_labels={"restarts": "Redémarrages"})

L'interface (choix, options, rejeu, comparaison) s'adapte automatiquement.
Les types d'événements inconnus du rejeu sont simplement affichés ; 'move'
(changement de couleur d'un sommet) est déjà pris en charge.
"""
from dataclasses import dataclass, field

from core import backtracking, welsh_powell

# Nombre maximal d'affectations enregistrées pour le rejeu : au-delà, l'algorithme
# est interrompu (Result.timed_out = True) et l'écran le signale clairement.
MAX_NODES = 20_000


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

    def default_options(self):
        return {name: values[0] for name, values in self.options.items()}


def _run_welsh_powell(graph, k, options, on_step, max_nodes, seed):
    return welsh_powell(graph, on_step=on_step)


def _run_backtracking(graph, k, options, on_step, max_nodes, seed):
    return backtracking(graph, k, ordering=options["ordering"],
                        forward_checking=options["forward_checking"],
                        seed=seed, max_nodes=max_nodes, on_step=on_step)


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
