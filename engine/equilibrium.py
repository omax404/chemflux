"""Equilibrium engine: pH, buffers, Ksp solubility, ICE tables, cell potentials.

Pure-python solvers (bisection), constant-temperature 298.15 K. All constants
come from data/*.csv rows that cite their sources; Kw = 1.0e-14 at 25 C
(definition/CRC Handbook).
"""
import csv
import math
from pathlib import Path

from core.errors import ChemFluxError
from core.result import no_prediction

DATA = Path(__file__).resolve().parent.parent / "data"
PKW = 14.0
KW = 1.0e-14
R_GAS = 8.314462618
T_STANDARD = 298.15


def load_pka(csv_path: Path = DATA / "pka.csv") -> dict[str, dict]:
    out = {}
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("species"):
                out[row["species"].strip()] = {
                    "name": row["name"].strip(),
                    "pka": float(row["pka"]),
                    "confidence": row["confidence"].strip(),
                    "source": row["source"].strip(),
                }
    return out


def load_ksp(csv_path: Path = DATA / "solubility.csv") -> dict[str, dict]:
    out = {}
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("compound"):
                out[row["compound"].strip()] = {
                    "ksp": float(row["ksp"]),
                    "cation_stoich": int(row["cation_stoich"]),
                    "anion_stoich": int(row["anion_stoich"]),
                    "confidence": row["confidence"].strip(),
                    "source": row["source"].strip(),
                }
    return out


def load_potentials(csv_path: Path = DATA / "potentials.csv") -> dict[str, dict]:
    out = {}
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("couple"):
                out[row["couple"].strip()] = {
                    "half_reaction": row["half_reaction"].strip(),
                    "E_V": float(row["E_V"]),
                    "n_electrons": int(row["n_electrons"]),
                    "confidence": row["confidence"].strip(),
                    "source": row["source"].strip(),
                }
    return out


# ------------------------------------------------------------------ pH ----
def solve_h_aq(conc_acid: float, ka: float) -> float:
    """Exact monoprotic weak-acid [H+] (with Kw) by bisection.

    Charge balance: h = A- + OH-, mass balance: C = HA + A-.
    """
    def equation(h: float) -> float:
        a_minus = conc_acid * ka / (h + ka)
        return a_minus + KW / h - h

    lo, hi = 1e-14, 1.0  # h between 1e-14 (pure base limit) and 1 M
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if equation(mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def ph_from_h(h: float) -> float:
    return -math.log10(h)


def acid_ph(concentration: float, pka: float | None) -> dict:
    """pH of a monoprotic acid solution. pka=None means a strong acid."""
    if concentration < 0:
        raise ChemFluxError("concentration cannot be negative", "INVALID_INPUT",
                            "Use a non-negative molar concentration.")
    if pka is None:  # strong acid: fully dissociated, Kw correction only
        h = max(concentration, KW ** 0.5) if concentration > 0 else KW ** 0.5
        method = "strong acid: [H+] = C (Kw correction for dilute solutions)"
    else:
        ka = 10 ** (-pka)
        h = solve_h_aq(concentration, ka)
        method = ("exact weak-acid solver: mass + charge balance incl. Kw, "
                  "bisection")
    return {
        "ph": round(ph_from_h(h), 3),
        "h_aq_M": f"{h:.3e}",
        "method": method,
    }


def strong_base_ph(concentration: float) -> dict:
    if concentration < 0:
        raise ChemFluxError("concentration cannot be negative", "INVALID_INPUT",
                            "Use a non-negative molar concentration.")
    oh = max(concentration, KW ** 0.5) if concentration > 0 else KW ** 0.5
    h = KW / oh
    return {"ph": round(ph_from_h(h), 3), "h_aq_M": f"{h:.3e}",
            "method": "strong base: [OH-] = C, pKw = 14.00 at 25 C"}


def buffer_ph(conc_acid: float, conc_base: float, pka: float) -> dict:
    if conc_acid <= 0 or conc_base <= 0:
        raise ChemFluxError(
            "buffer needs positive concentrations of both the acid and the "
            "conjugate base", "INVALID_INPUT",
            "Use Henderson-Hasselbalch with positive analytical concentrations.")
    return {
        "ph": round(pka + math.log10(conc_base / conc_acid), 3),
        "method": "Henderson-Hasselbalch: pH = pKa + log([A-]/[HA])",
    }


# ----------------------------------------------------------------- Ksp ----
def ksp_solubility(compound: str, common_ion_conc: float | None = None) -> dict:
    table = load_ksp()
    entry = table.get(compound)
    if entry is None:
        raise ChemFluxError(
            f"unknown compound {compound!r}", "UNKNOWN_SPECIES",
            f"Available: {', '.join(sorted(table))}", status=404,
        )
    a, b = entry["cation_stoich"], entry["anion_stoich"]
    ksp = entry["ksp"]
    if common_ion_conc and common_ion_conc > 0:
        # assume the common ion is the anion at fixed concentration
        s = ksp / (common_ion_conc ** b) / a
        method = (f"common-ion approximation: s = Ksp / [A-]^b / a "
                  f"(negligible vs {common_ion_conc} M)")
    else:
        s = (ksp / ((a ** a) * (b ** b))) ** (1.0 / (a + b))
        method = f"molar solubility from Ksp = (a s)^a (b s)^b"
    return {
        "compound": compound,
        "molar_solubility_M": f"{s:.3e}",
        "ksp": ksp,
        "method": method,
        "source": entry["source"],
        "confidence": entry["confidence"],
    }


# ----------------------------------------------------------------- ICE ----
def ice_equilibrium(equation: str, K: float,
                    initial_concentrations: dict[str, float]) -> dict:
    """Solve the equilibrium extent for a gas/solution reaction.

    equation example: 'N2(g) + 3 H2(g) -> 2 NH3(g)'
    initial_concentrations: {"N2(g)": 1.0, "H2(g)": 3.0, "NH3(g)": 0.0}
    """
    left, right = _parse_ice_equation(equation)   # [(species, coeff), ...]
    species_ids = [sp for sp, _ in dict.fromkeys(left + right)]
    init = {}
    for sp in species_ids:
        if sp not in initial_concentrations:
            raise ChemFluxError(
                f"no initial concentration given for {sp!r}", "INVALID_INPUT",
                f"Provide initial_concentrations for all species: {species_ids}")
        init[sp] = float(initial_concentrations[sp])

    # stoichiometric coefficients relative to the first product (extent x):
    # d[species] = nu_extent * dx. The reaction quotient must use the RAW
    # stoichiometric coefficients (nu_stoich), not the extent-normalised ones.
    n_ref = right[0][1]
    nu_extent: dict[str, float] = {}
    nu_stoich: dict[str, float] = {}
    for sp, coeff in right:
        nu_extent[sp] = coeff / n_ref
        nu_stoich[sp] = nu_stoich.get(sp, 0.0) + coeff
    for sp, coeff in left:
        nu_extent[sp] = -coeff / n_ref
        nu_stoich[sp] = nu_stoich.get(sp, 0.0) - coeff

    def conc_at_extent(x: float) -> dict[str, float]:
        return {sp: init[sp] + nu_extent[sp] * x for sp in species_ids}

    def reaction_quotient(x: float) -> float:
        c = conc_at_extent(x)
        num = 1.0
        den = 1.0
        for sp, coef in nu_stoich.items():
            conc = max(c[sp], 0.0)
            if coef > 0:
                num *= conc ** coef
            else:
                den *= conc ** (-coef)
        return num / den if den else math.inf

    # x limits: no species may go negative
    max_x = min((-init[sp] / nu_extent[sp] for sp in species_ids
                 if nu_extent[sp] < 0), default=math.inf)
    lo, hi = 0.0, max_x
    if reaction_quotient(lo) > K:  # reaction must run backwards: not supported
        raise ChemFluxError(
            "initial Q > K: reverse reaction not supported yet", "NO_PREDICTION",
            "Provide initial conditions with Q < K (products below equilibrium).",
        )
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        if reaction_quotient(mid) < K:
            lo = mid
        else:
            hi = mid
    x = 0.5 * (lo + hi)
    final = conc_at_extent(x)
    return {
        "equation": equation,
        "K": K,
        "extent": f"{x:.6g}",
        "final_concentrations_M": {sp: round(c, 6) for sp, c in final.items()},
        "method": "ICE table solved by bisection on the reaction quotient",
    }


def _parse_ice_equation(equation: str) -> tuple[list[tuple[str, float]],
                                                list[tuple[str, float]]]:
    """Parse 'N2(g) + 3 H2(g) -> 2 NH3(g)' into [(species, coeff), ...]."""
    if "->" not in equation:
        raise ChemFluxError("equation must contain '->'", "INVALID_INPUT",
                            'Example: "N2(g) + 3 H2(g) -> 2 NH3(g)"')
    left, right = equation.split("->")

    def parse(text: str) -> list[tuple[str, float]]:
        out: list[tuple[str, float]] = []
        pending_coeff: float | None = None
        for token in text.replace("+", " + ").split():
            if token == "+":
                continue
            coeff = 1.0
            if token and (token[0].isdigit() or token[0] == "."):
                i = 0
                while i < len(token) and (token[i].isdigit() or token[i] == "."):
                    i += 1
                if i < len(token):  # glued coefficient, e.g. "2NH3(g)"
                    coeff = float(token[:i])
                    token = token[i:]
                else:               # bare "2" before the next token
                    pending_coeff = float(token)
                    continue
            elif pending_coeff is not None:
                coeff = pending_coeff
            pending_coeff = None
            if token:
                out.append((token, coeff))
        return out

    return parse(left), parse(right)


# ---------------------------------------------------------------- cells ---
def cell_potential(cathode: str, anode: str) -> dict:
    table = load_potentials()
    for couple in (cathode, anode):
        if couple not in table:
            raise ChemFluxError(
                f"unknown couple {couple!r}", "UNKNOWN_SPECIES",
                f"Available couples: {', '.join(sorted(table))}", status=404,
            )
    e_cath = table[cathode]["E_V"]
    e_anod = table[anode]["E_V"]
    return {
        "cathode": cathode, "anode": anode,
        "E_cell_V": round(e_cath - e_anod, 4),
        "method": "E(cell) = E(cathode) - E(anode), standard states 298 K",
        "source": table[cathode]["source"],
        "confidence": "high" if table[cathode]["confidence"] == table[anode][
            "confidence"] == "high" else "medium",
    }
