"""Thermo plugin: reaction dH / dG / dS / K(T) with provenance and honest gaps."""
from core.result import Result


class ThermoPlugin:
    name = "thermo-hess-v2"
    kind = "thermo"
    description = ("Reaction dH, dG(T), dS and K(T) via Hess's law + van 't Hoff "
                   "extrapolation from data/thermo.csv, with atom-balance verification.")
    inputs = {"params": {"equation": "e.g. 'CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)'",
                         "temperature_K": "optional float (default 298.15 K)"}}
    outputs = {"dH_kJ_mol": "float or null", "dG_kJ_mol": "float or null",
               "dS_J_mol_K": "float or null", "equilibrium": "K envelope or no_prediction",
               "balance": "{balanced, imbalances}", "missing_data": "[species]"}
    confidence_rules = {
        "high": "all species rows are high-confidence transcriptions at 298.15 K",
        "medium": "medium-confidence row or van 't Hoff constant-dH/dS extrapolation",
        "low": "not used",
    }
    cost = "milliseconds"

    def __init__(self, thermo_data):
        self._data = thermo_data

    def run(self, mol_input, params: dict) -> dict:
        params = params or {}
        equation = params.get("equation", "").strip()
        if not equation:
            from core.errors import ChemFluxError
            raise ChemFluxError(
                "missing 'equation' parameter", "INVALID_INPUT",
                'Provide e.g. {"params": {"equation": '
                '"CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)"}}',
            )
        temp_k = float(params["temperature_K"]) if params.get("temperature_K") not in (None, "") else 298.15
        result = self._data.reaction_energies(equation, temperature_k=temp_k)
        result["envelope"] = Result(
            value=result["dH_kJ_mol"], units="kJ/mol",
            method="Hess's law: sum(nu * dHf) over products - reactants",
            source=result["source"], confidence=result["confidence"],
            notes=result["missing_data"],
        ).to_dict()
        return result
