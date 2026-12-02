"""Virtual lab plugin: mixtures, precipitation, titration, pH with provenance."""
from core.errors import ChemFluxError

from engine import lab


class LabPlugin:
    name = "virtual-lab-v1"
    kind = "lab"
    description = ("Virtual lab bench at 298.15 K: mix reagents, see ions, pH, "
                   "precipitates (Ksp) and titration curves; every value "
                   "carries method + source + confidence.")
    inputs = {"params": {"mode": "state | titrate", "volume_l": "float",
                         "contents": "[{species, moles}]",
                         "titrant": "{species, concentration_M}"}}
    outputs = {"ph": "envelope", "ions_M": "map", "precipitates": "[event]",
               "curve": "[{volume_added_l, ph}] (titrate mode)"}
    confidence_rules = {
        "high": "exact solvers on sourced constants (strong systems, weak acid, "
                "hydrolysis, Ksp)",
        "medium": "Henderson-Hasselbalch buffers (activity effects neglected)",
        "low": "not used",
    }
    cost = "milliseconds"

    def __init__(self):
        self._registry = lab.load_species()

    def species_list(self) -> list[dict]:
        return [{"species": sp, "name": e["name"], "kind": e["kind"]}
                for sp, e in sorted(self._registry.items())]

    def run(self, mol_input, params: dict) -> dict:
        mode = (params or {}).get("mode", "state")
        if mode == "state":
            mixture = lab.Mixture.from_request(params)
            for sp in mixture.moles:
                if sp not in self._registry:
                    raise ChemFluxError(
                        f"unknown lab species {sp!r}", "UNKNOWN_SPECIES",
                        f"Available: {', '.join(sorted(self._registry))}",
                        status=404)
            return lab.lab_state(mixture, self._registry)
        if mode == "titrate":
            titrant = params.get("titrant")
            if not isinstance(titrant, dict) or "species" not in titrant:
                raise ChemFluxError(
                    "titrate mode needs a titrant", "INVALID_INPUT",
                    'Provide "titrant": {"species": "NaOH", '
                    '"concentration_M": 1.0}.',
                )
            return lab.titrate(params, titrant,
                               increments=int(params.get("increments", 40)))
        raise ChemFluxError(
            f"unknown lab mode {mode!r}", "INVALID_INPUT",
            "Use mode=state or mode=titrate.",
        )
