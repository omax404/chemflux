"""Equilibrium plugin: pH, polyprotic speciation, buffers, Ksp, ICE, Nernst cells, titration curves."""
from core.errors import ChemFluxError

from engine import equilibrium as eq


class EquilibriumPlugin:
    name = "equilibrium-solver-v3"
    kind = "equilibrium"
    description = ("Aqueous/gas equilibrium calculations: exact pH (incl. dilute Kw), "
                   "polyprotic speciation, exact charge-balance titration curves with "
                   "dpH/dV and indicator matching, buffers + buffer capacity, exact Ksp "
                   "solubility, bidirectional ICE tables, and Nernst cell potentials.")
    inputs = {"params": {"mode": "ph | polyprotic | titration | buffer | ksp | ice | cell", "...": "mode fields"}}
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
                "Use one of: ph, polyprotic, titration, buffer, ksp, ice, cell.",
            )
        handler = {
            "ph": self._ph, "polyprotic": self._polyprotic,
            "titration": self._titration,
            "buffer": self._buffer, "ksp": self._ksp,
            "ice": self._ice, "cell": self._cell,
        }.get(mode)
        if handler is None:
            raise ChemFluxError(
                f"unknown mode {mode!r}", "INVALID_INPUT",
                "Use one of: ph, polyprotic, titration, buffer, ksp, ice, cell.",
            )
        return handler(params)

    def _ph(self, params: dict) -> dict:
        conc = float(params["concentration"])
        pka = params.get("pka")
        if pka is None or pka == "":
            result = eq.acid_ph(conc, None)
        else:
            result = eq.acid_ph(conc, float(pka))
        result["mode"] = "ph"
        result["source"] = ("pKa from data/pka.csv (sourced rows); Kw = 1.0e-14 "
                            "at 25 C (CRC Handbook / definition)")
        result["confidence"] = "high"
        return result

    def _polyprotic(self, params: dict) -> dict:
        conc = float(params["concentration"])
        raw_pkas = params.get("pkas")
        if isinstance(raw_pkas, str):
            pkas = [float(x.strip()) for x in raw_pkas.split(",") if x.strip()]
        elif isinstance(raw_pkas, list):
            pkas = [float(x) for x in raw_pkas]
        else:
            raise ChemFluxError("missing 'pkas' list", "INVALID_INPUT",
                                "Example: [2.12, 7.21, 12.32] for H3PO4.")
        result = eq.polyprotic_ph(conc, pkas)
        ph_grid = [round(i * 0.5, 1) for i in range(29)]
        labels = list(result["fractions"].keys())
        curves = {lbl: [] for lbl in labels}
        for ph_val in ph_grid:
            alphas = eq.polyprotic_fractions(10.0 ** (-ph_val), result["pkas"])
            for lbl, a in zip(labels, alphas):
                curves[lbl].append([ph_val, round(a, 4)])
        result["speciation_curves"] = curves
        result["mode"] = "polyprotic"
        result["source"] = "User-supplied pKa values; Kw = 1.0e-14 at 25 C (exact charge balance)"
        result["confidence"] = "high"
        return result

    def _titration(self, params: dict) -> dict:
        conc_acid = float(params["conc_acid"])
        vol_acid = float(params.get("vol_acid_mL", 25.0))
        conc_titrant = float(params["conc_titrant"])
        raw_pkas = params.get("pkas")
        pkas = None
        if isinstance(raw_pkas, str) and raw_pkas.strip():
            pkas = [float(x.strip()) for x in raw_pkas.split(",") if x.strip()]
        elif isinstance(raw_pkas, list) and raw_pkas:
            pkas = [float(x) for x in raw_pkas]
        max_vol = params.get("max_vol_mL")
        analyte_type = params.get("analyte_type", "acid")
        result = eq.titration_curve(
            conc_acid, vol_acid, conc_titrant, pkas=pkas,
            max_vol_ml=float(max_vol) if max_vol not in (None, "") else None,
            analyte_type=analyte_type,
        )
        result["mode"] = "titration"
        return result

    def _buffer(self, params: dict) -> dict:
        result = eq.buffer_ph(float(params["concentration_acid"]),
                              float(params["concentration_base"]),
                              float(params["pka"]))
        result["mode"] = "buffer"
        result["source"] = "Henderson-Hasselbalch & exact charge balance; pKa from data/pka.csv"
        result["confidence"] = "medium"
        return result

    def _ksp(self, params: dict) -> dict:
        common = params.get("common_ion_concentration")
        result = eq.ksp_solubility(
            params["compound"],
            float(common) if common not in (None, "") else None,
        )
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
        q_val = float(params["Q"]) if params.get("Q") not in (None, "") else 1.0
        t_val = float(params["temperature_K"]) if params.get("temperature_K") not in (None, "") else 298.15
        result = eq.cell_potential(params["cathode"], params["anode"],
                                   Q=q_val, temperature_k=t_val)
        result["mode"] = "cell"
        return result
