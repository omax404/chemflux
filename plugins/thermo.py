"""Thermo plugin: reaction dH / dG / K with provenance and honest gaps."""
from core.result import Result


class ThermoPlugin:
    name = "thermo-hess-v1"
    kind = "thermo"
    description = ("Reaction dH, dG and K at 298.15 K via Hess's law from "
                   "data/thermo.csv (every row cites a source).")
    inputs = {"params": {"equation": "e.g. 'CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)'",
                         "structure": "optional molecule input (ignored)"}}
    outputs = {"dH_kJ_mol": "float", "dG_kJ_mol": "float or null",
               "equilibrium": "K envelope or no_prediction",
               "missing_data": "[species] with blank values"}
    confidence_rules = {
        "high": "all species rows are high-confidence transcriptions with sources",
        "medium": "at least one species row is a medium-confidence transcription",
        "low": "not used",
    }
    cost = "milliseconds"

    def __init__(self, thermo_data):
        self._data = thermo_data

    def run(self, mol_input, params: dict) -> dict:
        equation = (params or {}).get("equation", "").strip()
        if not equation:
            from core.errors import ChemFluxError
            raise ChemFluxError(
                "missing 'equation' parameter", "INVALID_INPUT",
                'Provide e.g. {"params": {"equation": '
                '"CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)"}}',
            )
        result = self._data.reaction_energies(equation)
        result["envelope"] = Result(
            value=result["dH_kJ_mol"], units="kJ/mol",
            method="Hess's law: sum(nu * dHf) over products - reactants",
            source=result["source"], confidence=result["confidence"],
            notes=result["missing_data"],
        ).to_dict()
        return result
