"""Equilibrium plugin: pH, Ksp, ICE tables and cell potentials."""
from core.errors import ChemFluxError
from core.result import Result

from engine import equilibrium as eq


class EquilibriumPlugin:
    name = "equilibrium-solver-v1"
    kind = "equilibrium"
    description = ("Aqueous/gas equilibrium calculations at 298 K: exact pH, "
                   "Henderson-Hasselbalch buffers, Ksp solubility (incl. common "
                   "ion), ICE tables, standard cell potentials.")
    inputs = {"params": {"mode": "ph | buffer | ksp | ice | cell", "...": "mode fields"}}
    outputs = {"mode-specific result": "each with method, source and confidence"}
    confidence_rules = {
        "high": "solver math is exact; constants come from sourced CSV rows",
        "medium": "Henderson-Hasselbalch neglects activity coefficients",
        "low": "not used",
    }
    cost = "milliseconds"

    def run(self, mol_input, params: dict) -> dict:
        mode = (params or {}).get("mode", "").strip()
        if not mode:
            raise ChemFluxError(
                "missing 'mode' parameter", "INVALID_INPUT",
                "Use one of: ph, buffer, ksp, ice, cell.",
            )
        handler = {
            "ph": self._ph, "buffer": self._buffer, "ksp": self._ksp,
            "ice": self._ice, "cell": self._cell,
        }.get(mode)
        if handler is None:
            raise ChemFluxError(
                f"unknown mode {mode!r}", "INVALID_INPUT",
                "Use one of: ph, buffer, ksp, ice, cell.",
            )
        return handler(params)

    def _ph(self, params: dict) -> dict:
        conc = float(params["concentration"])
        pka = params.get("pka")
        if pka is None:  # strong acid
            result = eq.acid_ph(conc, None)
        else:
            result = eq.acid_ph(conc, float(pka))
        result["mode"] = "ph"
        result["source"] = ("pKa from data/pka.csv (sourced rows); Kw = 1.0e-14 "
                            "at 25 C (CRC Handbook / definition)")
        result["confidence"] = "high"
        return result

    def _buffer(self, params: dict) -> dict:
        result = eq.buffer_ph(float(params["concentration_acid"]),
                              float(params["concentration_base"]),
                              float(params["pka"]))
        result["mode"] = "buffer"
        result["source"] = "Henderson-Hasselbalch (textbook); pKa from data/pka.csv"
        result["confidence"] = "medium"  # activity effects neglected
        return result

    def _ksp(self, params: dict) -> dict:
        result = eq.ksp_solubility(params["compound"],
                                   params.get("common_ion_concentration"))
        result["mode"] = "ksp"
        return result

    def _ice(self, params: dict) -> dict:
        result = eq.ice_equilibrium(params["equation"], float(params["K"]),
                                    params["initial_concentrations"])
        result["mode"] = "ice"
        result["confidence"] = "high"
        result["source"] = "K supplied by the caller; solver math is exact"
        return result

    def _cell(self, params: dict) -> dict:
        result = eq.cell_potential(params["cathode"], params["anode"])
        result["mode"] = "cell"
        return result
