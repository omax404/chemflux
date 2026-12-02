"""Thermodynamics engine: reaction dH, dG and K from data/thermo.csv.

Every species row carries a source; missing values (blank cells) mean the
calculation honestly returns "no prediction" instead of a guess.
"""
import csv
import math
from dataclasses import dataclass
from pathlib import Path

from core.errors import ChemFluxError
from core.result import no_prediction
from core.units import R_GAS

DEFAULT_THERMO_CSV = Path(__file__).resolve().parent.parent / "data" / "thermo.csv"

T_STANDARD = 298.15  # K


@dataclass
class Species:
    species: str
    formula: str
    phase: str
    dHf: float | None
    dGf: float | None
    confidence: str
    source: str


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
        left, right = equation.split("->")
        return (_parse_side(left), _parse_side(right))

    # ------------------------------------------------------------ values ----
    def reaction_energies(self, equation: str) -> dict:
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
        )
        result = {
            "equation": equation,
            "dH_kJ_mol": round(dH, 2),
            "dG_kJ_mol": round(dG, 2) if not missing_dg else None,
            "confidence": lowest,
            "source": "dH/dG via Hess's law from data/thermo.csv "
                      "(each species row cites its source)",
            "missing_data": sorted(set(missing_dh + missing_dg)),
        }
        if missing_dg:
            result["equilibrium"] = no_prediction(
                "standard Gibbs energy of formation missing for: "
                + ", ".join(sorted(set(missing_dg))),
                "Add the dGf_kJ_mol value (with a source) to data/thermo.csv.",
            )
        else:
            ln_k = -dG * 1000.0 / (R_GAS * T_STANDARD)
            result["equilibrium"] = {
                "K_298K": f"{math.exp(ln_k):.3e}",
                "ln_K": round(ln_k, 2),
                "method": "K = exp(-dG/(R T)) at 298.15 K",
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
            # a bare "2" before the next token is a stoichiometric coefficient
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
