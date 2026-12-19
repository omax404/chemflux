"""Kinetics plugin: Arrhenius, integrated laws, order/k and Arrhenius fitting."""
from core.errors import ChemFluxError

from engine import kinetics as kin


class KineticsPlugin:
    name = "kinetics-math-v2"
    kind = "kinetics"
    description = ("Rate-law math from user-supplied numbers: Arrhenius k, "
                   "integrated rate laws, half-lives, order/k fitting, two-point Ea, "
                   "and multi-point Arrhenius regression. No built-in rate data.")
    inputs = {"params": {"mode": "arrhenius | rate_law | fit | activation_energy | fit_arrhenius",
                         "...": "mode fields"}}
    outputs = {"mode-specific result": "each with method, source, confidence"}
    confidence_rules = {
        "high": "closed-form math or linear regression on the supplied inputs",
        "medium": "not used",
        "low": "not used",
    }
    cost = "milliseconds"

    def run(self, mol_input, params: dict) -> dict:
        mode = (params or {}).get("mode", "").strip()
        handlers = {
            "arrhenius": self._arrhenius,
            "rate_law": self._rate_law,
            "fit": self._fit,
            "activation_energy": self._ea,
            "fit_arrhenius": self._fit_arrhenius,
        }
        if mode not in handlers:
            raise ChemFluxError(
                f"unknown mode {mode!r}", "INVALID_INPUT",
                "Use mode=arrhenius, rate_law, fit, activation_energy or fit_arrhenius.",
            )
        return handlers[mode](params)

    def _arrhenius(self, params: dict) -> dict:
        result = kin.arrhenius_rate_constant(float(params["A"]),
                                             float(params["Ea_kJ_mol"]),
                                             float(params["temperature_K"]))
        result["mode"] = "arrhenius"
        return result

    def _rate_law(self, params: dict) -> dict:
        result = kin.concentration_at_time(int(params["order"]),
                                           float(params["k"]),
                                           float(params["c0"]),
                                           float(params["t"]))
        result["mode"] = "rate_law"
        return result

    def _fit(self, params: dict) -> dict:
        result = kin.fit_rate_law(
            [float(t) for t in params["times"]],
            [float(c) for c in params["concentrations"]])
        result["mode"] = "fit"
        return result

    def _ea(self, params: dict) -> dict:
        result = kin.activation_energy(float(params["k1"]),
                                       float(params["T1"]),
                                       float(params["k2"]),
                                       float(params["T2"]))
        result["mode"] = "activation_energy"
        return result

    def _fit_arrhenius(self, params: dict) -> dict:
        result = kin.fit_arrhenius(
            [float(t) for t in params["temperatures_K"]],
            [float(k) for k in params["rate_constants"]])
        result["mode"] = "fit_arrhenius"
        return result
