"""Stoichiometry plugin: exact equation balancer, molar mass, limiting reagent."""
from core.errors import ChemFluxError
from engine import stoich


class StoichPlugin:
    name = "stoich-exact-v1"
    kind = "stoich"
    description = ("Exact rational chemical equation balancer (supports redox & ionic "
                   "charges), IUPAC 2021 molar mass & elemental composition, and "
                   "limiting reagent / theoretical yield calculator.")
    inputs = {"params": {"mode": "balance | molar_mass | limiting", "...": "mode fields"}}
    outputs = {"mode-specific result": "each with method, source, and confidence"}
    confidence_rules = {
        "high": "exact rational linear algebra + IUPAC 2021 standard atomic weights",
        "medium": "not used",
        "low": "not used",
    }
    cost = "milliseconds"

    def run(self, mol_input, params: dict) -> dict:
        params = params or {}
        mode = params.get("mode", "balance").strip()
        if mode == "balance":
            eq = params.get("equation", "").strip()
            if not eq:
                raise ChemFluxError("missing 'equation' parameter", "INVALID_INPUT",
                                    'Example: "Fe + O2 -> Fe2O3"')
            res = stoich.balance_equation(eq)
            res["mode"] = "balance"
            return res
        if mode == "molar_mass":
            formula = params.get("formula", "").strip()
            if not formula:
                raise ChemFluxError("missing 'formula' parameter", "INVALID_INPUT",
                                    'Example: "CuSO4.5H2O" or "Ca(OH)2"')
            res = stoich.molar_mass(formula)
            res["mode"] = "molar_mass"
            return res
        if mode == "limiting":
            eq = params.get("equation", "").strip()
            amounts = params.get("amounts_g")
            if not eq or not isinstance(amounts, dict):
                raise ChemFluxError(
                    "limiting mode requires 'equation' and 'amounts_g' dict",
                    "INVALID_INPUT",
                    'Example: {"equation": "Fe + O2 -> Fe2O3", "amounts_g": {"Fe": 10, "O2": 5}}',
                )
            res = stoich.limiting_reagent(eq, amounts)
            res["mode"] = "limiting"
            return res
        raise ChemFluxError(
            f"unknown mode {mode!r}", "INVALID_INPUT",
            "Use mode=balance, molar_mass, or limiting.",
        )
