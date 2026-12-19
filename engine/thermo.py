"""Thermodynamics engine: reaction dH, dG, dS, K(T) and balance verification.

Every species row carries a source; missing values (blank cells) mean the
calculation honestly returns None / "no prediction" instead of a guess.
"""
import csv
import math
import re
from dataclasses import dataclass
from pathlib import Path

from core.errors import ChemFluxError
from core.result import no_prediction
from core.units import R_GAS

DEFAULT_THERMO_CSV = Path(__file__).resolve().parent.parent / "data" / "thermo.csv"

T_STANDARD = 298.15  # K

_FORMULA_ELEM = re.compile(r"([A-Z][a-z]*)(\d*)")
_PHASE_SUFFIX = re.compile(r"\((?:g|l|s|aq)\)$")
_CHARGE_SUFFIX = re.compile(r"(?:\(\d*[+-]\)|[+-]\d*|\d+[+-])$")


@dataclass
class Species:
    species: str
    formula: str
    phase: str
    dHf: float | None
    dGf: float | None
    confidence: str
    source: str


def _format_exp_scientific(ln_val: float) -> str:
    """Format exp(ln_val) safely in scientific notation without float overflow."""
    if abs(ln_val) < 700.0:
        return f"{math.exp(ln_val):.3e}"
    log10_val = ln_val / math.log(10.0)
    exp_int = math.floor(log10_val)
    mantissa = 10.0 ** (log10_val - exp_int)
    sign = "+" if exp_int >= 0 else "-"
    return f"{mantissa:.3f}e{sign}{abs(exp_int)}"


def _atom_counts(formula: str) -> dict[str, int]:
    """Count atoms in a simple chemical formula (strips phase and trailing charge)."""
    clean = _PHASE_SUFFIX.sub("", formula.strip())
    clean = _CHARGE_SUFFIX.sub("", clean)
    # expand one level of parentheses e.g. Ca(OH)2
    while "(" in clean:
        expanded = re.sub(
            r"\(([^()]+)\)(\d*)",
            lambda m: "".join(
                f"{el}{(int(cnt or 1) * int(m.group(2) or 1))}"
                for el, cnt in _FORMULA_ELEM.findall(m.group(1))
            ),
            clean,
        )
        if expanded == clean:
            break
        clean = expanded
    counts: dict[str, int] = {}
    for el, cnt in _FORMULA_ELEM.findall(clean):
        counts[el] = counts.get(el, 0) + int(cnt or 1)
    return counts


class ThermoData:
    def __init__(self, csv_path: Path = DEFAULT_THERMO_CSV):
        self.csv_path = Path(csv_path)
        self.species: dict[str, Species] = {}
        self.load()

    def load(self) -> None:
        self.species = {}
        with open(self.csv_path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if not row.get("species"):
                    continue
                self.species[row["species"].strip()] = Species(
                    species=row["species"].strip(),
                    formula=row["formula"].strip(),
                    phase=row["phase"].strip(),
                    dHf=float(row["dHf_kJ_mol"]) if (row["dHf_kJ_mol"] or "").strip()
                    else None,
                    dGf=float(row["dGf_kJ_mol"]) if (row["dGf_kJ_mol"] or "").strip()
                    else None,
                    confidence=row["confidence"].strip() or "medium",
                    source=row["source"].strip(),
                )

    # ------------------------------------------------------------ parsing --
    @staticmethod
    def parse_equation(equation: str) -> tuple[dict[str, float], dict[str, float]]:
        """Parse 'CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)'.

        Returns (reactants, products) as {species_id: stoichiometric coefficient}.
        """
        if "->" not in equation:
            raise ChemFluxError(
                "equation must contain '->' between reactants and products",
                "INVALID_INPUT",
                'Example: "CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)"',
            )
        left, right = equation.split("->", 1)
        return (_parse_side(left), _parse_side(right))

    def _check_atom_balance(self, reactants: dict[str, float],
                            products: dict[str, float]) -> dict:
        lhs: dict[str, float] = {}
        rhs: dict[str, float] = {}
        for sp_id, nu in reactants.items():
            for el, n in _atom_counts(self.species[sp_id].formula).items():
                lhs[el] = lhs.get(el, 0.0) + nu * n
        for sp_id, nu in products.items():
            for el, n in _atom_counts(self.species[sp_id].formula).items():
                rhs[el] = rhs.get(el, 0.0) + nu * n
        imbalances = {}
        for el in sorted(set(lhs) | set(rhs)):
            diff = rhs.get(el, 0.0) - lhs.get(el, 0.0)
            if abs(diff) > 1e-6:
                imbalances[el] = {"reactants": round(lhs.get(el, 0.0), 4),
                                  "products": round(rhs.get(el, 0.0), 4)}
        return {"balanced": not imbalances, "imbalances": imbalances}

    # ------------------------------------------------------------ values ----
    def reaction_energies(self, equation: str,
                          temperature_k: float = T_STANDARD) -> dict:
        if temperature_k <= 0:
            raise ChemFluxError(
                "temperature_K must be positive", "INVALID_INPUT",
                "Provide an absolute temperature in Kelvin (e.g. 298.15).",
            )
        reactants, products = self.parse_equation(equation)
        missing_dh, missing_dg = [], []
        dH = 0.0
        dG = 0.0
        for sign, side in ((-1, reactants), (+1, products)):
            for sp_id, nu in side.items():
                sp = self.species.get(sp_id)
                if sp is None:
                    raise ChemFluxError(
                        f"unknown species {sp_id!r}", "UNKNOWN_SPECIES",
                        f"Available species ids: {', '.join(sorted(self.species))}",
                        status=404,
                    )
                if sp.dHf is None:
                    missing_dh.append(sp_id)
                else:
                    dH += sign * nu * sp.dHf
                if sp.dGf is None:
                    missing_dg.append(sp_id)
                else:
                    dG += sign * nu * sp.dGf

        lowest = min(
            (self.species[i].confidence for side in (reactants, products)
             for i in side if i in self.species),
            key={"high": 0, "medium": 1, "low": 2}.get,
            default="low",
        )
        is_vanthoff = abs(temperature_k - T_STANDARD) > 1e-6
        if is_vanthoff and lowest == "high":
            lowest = "medium"

        dH_out = round(dH, 2) if not missing_dh else None
        dG_298 = round(dG, 2) if not missing_dg else None
        dS_J_mol_K = None
        dG_T = dG_298
        inversion_T_K = None

        if not missing_dh and not missing_dg:
            dS_kJ = (dH - dG) / T_STANDARD
            dS_J_mol_K = round(dS_kJ * 1000.0, 2)
            if is_vanthoff:
                dG_T = round(dH - temperature_k * dS_kJ, 2)
            if abs(dS_kJ) > 1e-9 and (dH * dS_kJ > 0):
                inversion_T_K = round(dH / dS_kJ, 1)

        balance = self._check_atom_balance(reactants, products)
        result = {
            "equation": equation,
            "temperature_K": round(temperature_k, 2),
            "dH_kJ_mol": dH_out,
            "dG_kJ_mol": dG_T,
            "dS_J_mol_K": dS_J_mol_K,
            "inversion_T_K": inversion_T_K,
            "spontaneous": (dG_T < 0) if dG_T is not None else None,
            "balance": balance,
            "confidence": lowest,
            "source": "dH/dG via Hess's law from data/thermo.csv "
                      "(each species row cites its source)"
                      + ("; van 't Hoff constant-dH/dS extrapolation to "
                         f"{temperature_k:.2f} K" if is_vanthoff else ""),
            "missing_data": sorted(set(missing_dh + missing_dg)),
        }
        if missing_dg or (is_vanthoff and missing_dh):
            reasons = []
            if missing_dg:
                reasons.append("standard Gibbs energy of formation missing for: "
                               + ", ".join(sorted(set(missing_dg))))
            if is_vanthoff and missing_dh:
                reasons.append("standard enthalpy of formation missing for: "
                               + ", ".join(sorted(set(missing_dh))))
            result["equilibrium"] = no_prediction(
                "; ".join(reasons),
                "Add the missing values (with a source) to data/thermo.csv.",
            )
        else:
            dG_eff = dG if not is_vanthoff else (dH - temperature_k * (dH - dG) / T_STANDARD)
            ln_k = -dG_eff * 1000.0 / (R_GAS * temperature_k)
            k_str = _format_exp_scientific(ln_k)
            result["equilibrium"] = {
                "K_298K": _format_exp_scientific(-dG * 1000.0 / (R_GAS * T_STANDARD)),
                "K_T": k_str,
                "ln_K": round(ln_k, 2),
                "temperature_K": round(temperature_k, 2),
                "method": (
                    f"van 't Hoff: K(T) = exp(-dG(T)/(R T)) at {temperature_k:.2f} K "
                    "(constant dH, dS)"
                    if is_vanthoff else "K = exp(-dG/(R T)) at 298.15 K"
                ),
            }
        return result


def _parse_side(text: str) -> dict[str, float]:
    """Parse 'CH4(g) + 2 O2(g)' into {"CH4(g)": 1.0, "O2(g)": 2.0}."""
    side: dict[str, float] = {}
    pending_coeff: float | None = None
    for token in text.replace("+", " + ").split():
        if token == "+":
            continue
        coeff = 1.0
        if token and (token[0].isdigit() or token[0] == "."):
            i = 0
            while i < len(token) and (token[i].isdigit() or token[i] == "."):
                i += 1
            if i < len(token):
                coeff = float(token[:i])
                token = token[i:]
            else:
                pending_coeff = float(token)
                continue
        elif pending_coeff is not None:
            coeff = pending_coeff
        pending_coeff = None
        if token:
            side[token] = side.get(token, 0.0) + coeff
    if pending_coeff is not None:
        raise ChemFluxError(
            "equation ends with a dangling coefficient", "INVALID_INPUT",
            'Example: "CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)"',
        )
    return side
