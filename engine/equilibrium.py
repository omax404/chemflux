"""Equilibrium engine: pH, polyprotic speciation, buffers, Ksp, ICE tables, Nernst cells.

Pure-python solvers (exact quadratic / log-space bisection), constant-temperature
298.15 K default (Nernst supports custom T). All constants come from data/*.csv
rows that cite their sources; Kw = 1.0e-14 at 25 C (definition/CRC Handbook).
"""
import csv
import math
from pathlib import Path

from core.errors import ChemFluxError

DATA = Path(__file__).resolve().parent.parent / "data"
PKW = 14.0
KW = 1.0e-14
R_GAS = 8.314462618
FARADAY = 96485.33212  # C / mol (CODATA 2018 exact)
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
    """Exact monoprotic weak-acid [H+] (with Kw) by log-space bisection.

    Charge balance: h = A- + OH-, mass balance: C = HA + A-.
    """
    if conc_acid == 0:
        return KW ** 0.5

    def equation(h: float) -> float:
        a_minus = conc_acid * ka / (h + ka)
        return a_minus + KW / h - h

    lo_log = -15.0
    hi_log = max(2.0, math.log10(conc_acid + 1.0) + 1.0)
    for _ in range(200):
        mid = 0.5 * (lo_log + hi_log)
        if equation(10.0 ** mid) > 0:
            lo_log = mid
        else:
            hi_log = mid
    return 10.0 ** (0.5 * (lo_log + hi_log))


def ph_from_h(h: float) -> float:
    return -math.log10(h)


def acid_ph(concentration: float, pka: float | None) -> dict:
    """pH of a monoprotic acid solution. pka=None means a strong acid."""
    if concentration < 0:
        raise ChemFluxError("concentration cannot be negative", "INVALID_INPUT",
                            "Use a non-negative molar concentration.")
    if pka is None:  # strong acid: exact quadratic charge balance h^2 - C*h - Kw = 0
        h = 0.5 * (concentration + math.sqrt(concentration * concentration + 4.0 * KW))
        method = "strong acid: exact charge balance [H+] = (C + sqrt(C^2 + 4 Kw))/2"
    else:
        ka = 10.0 ** (-pka)
        h = solve_h_aq(concentration, ka)
        method = ("exact weak-acid solver: mass + charge balance incl. Kw, "
                  "log-space bisection")
    return {
        "ph": round(ph_from_h(h), 3),
        "h_aq_M": f"{h:.3e}",
        "method": method,
    }


def strong_base_ph(concentration: float) -> dict:
    if concentration < 0:
        raise ChemFluxError("concentration cannot be negative", "INVALID_INPUT",
                            "Use a non-negative molar concentration.")
    oh = 0.5 * (concentration + math.sqrt(concentration * concentration + 4.0 * KW))
    h = KW / oh
    return {
        "ph": round(ph_from_h(h), 3),
        "h_aq_M": f"{h:.3e}",
        "method": "strong base: exact charge balance [OH-] = (C + sqrt(C^2 + 4 Kw))/2, pKw = 14.00 at 25 C",
    }


def polyprotic_fractions(h: float, pkas: list[float]) -> list[float]:
    """Fractional abundances alpha_0 .. alpha_n for an n-protic acid at [H+] = h."""
    kas = [10.0 ** (-p) for p in pkas]
    n = len(kas)
    terms = [h ** n]
    prod = 1.0
    for j in range(1, n + 1):
        prod *= kas[j - 1]
        terms.append(prod * (h ** (n - j)))
    denom = sum(terms)
    return [t / denom for t in terms]


def polyprotic_ph(concentration: float, pkas: list[float]) -> dict:
    """Exact pH and fractional speciation for a polyprotic acid H_n A."""
    if concentration < 0:
        raise ChemFluxError("concentration cannot be negative", "INVALID_INPUT",
                            "Use a non-negative molar concentration.")
    if not pkas or len(pkas) > 6:
        raise ChemFluxError("provide 1 to 6 pKa values", "INVALID_INPUT",
                            "Example: [2.12, 7.21, 12.32] for H3PO4.")
    ordered = sorted(float(p) for p in pkas)

    def balance(h: float) -> float:
        alphas = polyprotic_fractions(h, ordered)
        neg_charge = concentration * sum(j * a for j, a in enumerate(alphas))
        return neg_charge + KW / h - h

    lo_log = -15.0
    hi_log = max(2.0, math.log10(concentration * len(ordered) + 1.0) + 1.0)
    for _ in range(200):
        mid = 0.5 * (lo_log + hi_log)
        if balance(10.0 ** mid) > 0:
            lo_log = mid
        else:
            hi_log = mid
    h = 10.0 ** (0.5 * (lo_log + hi_log))
    alphas = polyprotic_fractions(h, ordered)
    n = len(ordered)
    labels = []
    for j in range(n + 1):
        h_rem = n - j
        h_str = "" if h_rem == 0 else ("H" if h_rem == 1 else f"H{h_rem}")
        q_str = "" if j == 0 else ("-" if j == 1 else f"{j}-")
        labels.append(f"{h_str}A{q_str}")
    return {
        "ph": round(ph_from_h(h), 3),
        "h_aq_M": f"{h:.3e}",
        "pkas": ordered,
        "fractions": {lbl: round(a, 5) for lbl, a in zip(labels, alphas)},
        "concentrations_M": {lbl: f"{concentration * a:.3e}" for lbl, a in zip(labels, alphas)},
        "method": f"exact {n}-protic charge + mass balance incl. Kw (log-space bisection)",
    }


def buffer_ph(conc_acid: float, conc_base: float, pka: float) -> dict:
    if conc_acid <= 0 or conc_base <= 0:
        raise ChemFluxError(
            "buffer needs positive concentrations of both the acid and the "
            "conjugate base", "INVALID_INPUT",
            "Use Henderson-Hasselbalch with positive analytical concentrations.")
    hh_ph = pka + math.log10(conc_base / conc_acid)
    # Also compute exact charge-balance pH (Na+ = conc_base, C_tot = conc_acid + conc_base)
    ka = 10.0 ** (-pka)
    c_tot = conc_acid + conc_base

    def balance(h: float) -> float:
        return conc_base + h - KW / h - c_tot * ka / (ka + h)

    lo_log, hi_log = -15.0, max(2.0, math.log10(c_tot + 1.0) + 1.0)
    for _ in range(200):
        mid = 0.5 * (lo_log + hi_log)
        if balance(10.0 ** mid) > 0:
            hi_log = mid
        else:
            lo_log = mid
    h_exact = 10.0 ** (0.5 * (lo_log + hi_log))
    beta = 2.302585093 * (KW / h_exact + h_exact + c_tot * ka * h_exact / ((ka + h_exact) ** 2))
    return {
        "ph": round(hh_ph, 3),
        "ph_exact": round(ph_from_h(h_exact), 3),
        "buffer_capacity_M": round(beta, 4),
        "method": "Henderson-Hasselbalch: pH = pKa + log([A-]/[HA]) (exact charge balance + Van Slyke buffer capacity also reported)",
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
    if common_ion_conc is not None and common_ion_conc < 0:
        raise ChemFluxError("common ion concentration cannot be negative",
                            "INVALID_INPUT", "Provide a non-negative molarity.")
    if common_ion_conc and common_ion_conc > 0:
        # Exact solution of (a*s)^a * (C + b*s)^b = Ksp via bisection
        s_pure = (ksp / ((a ** a) * (b ** b))) ** (1.0 / (a + b))
        lo, hi = 0.0, s_pure
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            q = ((a * mid) ** a) * ((common_ion_conc + b * mid) ** b)
            if q < ksp:
                lo = mid
            else:
                hi = mid
        s = 0.5 * (lo + hi)
        s_approx = ((ksp / (common_ion_conc ** b)) ** (1.0 / a)) / a
        method = (f"exact common-ion solver: (a s)^a (C + b s)^b = Ksp "
                  f"(approx = {s_approx:.3e} M at C = {common_ion_conc} M)")
    else:
        s = (ksp / ((a ** a) * (b ** b))) ** (1.0 / (a + b))
        method = "molar solubility from Ksp = (a s)^a (b s)^b"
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
    """Solve the equilibrium extent (forward OR reverse) for a reaction.

    equation example: 'N2(g) + 3 H2(g) -> 2 NH3(g)'
    initial_concentrations: {"N2(g)": 1.0, "H2(g)": 3.0, "NH3(g)": 0.0}
    """
    if K <= 0:
        raise ChemFluxError("equilibrium constant K must be positive",
                            "INVALID_INPUT", "Provide K > 0.")
    left, right = _parse_ice_equation(equation)   # [(species, coeff), ...]
    species_ids = [sp for sp, _ in dict.fromkeys(left + right)]
    init = {}
    for sp in species_ids:
        if sp not in initial_concentrations:
            raise ChemFluxError(
                f"no initial concentration given for {sp!r}", "INVALID_INPUT",
                f"Provide initial_concentrations for all species: {species_ids}")
        val = float(initial_concentrations[sp])
        if val < 0:
            raise ChemFluxError(f"negative initial concentration for {sp!r}",
                                "INVALID_INPUT", "Use concentrations >= 0.")
        init[sp] = val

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
        if den == 0.0:
            return math.inf if num > 0 else 0.0
        return num / den

    max_x = min((-init[sp] / nu_extent[sp] for sp in species_ids
                 if nu_extent[sp] < 0), default=math.inf)
    min_x = max((-init[sp] / nu_extent[sp] for sp in species_ids
                 if nu_extent[sp] > 0), default=-math.inf)

    q0 = reaction_quotient(0.0)
    if abs(q0 - K) <= 1e-12 * max(1.0, K):
        x = 0.0
        direction = "at equilibrium"
    elif q0 < K:
        lo, hi = 0.0, max_x
        for _ in range(300):
            mid = 0.5 * (lo + hi)
            if reaction_quotient(mid) < K:
                lo = mid
            else:
                hi = mid
        x = 0.5 * (lo + hi)
        direction = "forward"
    else:
        lo, hi = min_x, 0.0
        for _ in range(300):
            mid = 0.5 * (lo + hi)
            if reaction_quotient(mid) < K:
                lo = mid
            else:
                hi = mid
        x = 0.5 * (lo + hi)
        direction = "reverse"

    final = conc_at_extent(x)
    return {
        "equation": equation,
        "K": K,
        "Q_initial": "inf" if math.isinf(q0) else round(q0, 6),
        "direction": direction,
        "extent": f"{x:.6g}",
        "final_concentrations_M": {sp: round(c, 6) for sp, c in final.items()},
        "method": "ICE table solved by bisection on the reaction quotient (forward and reverse)",
    }


def _parse_ice_equation(equation: str) -> tuple[list[tuple[str, float]],
                                                list[tuple[str, float]]]:
    """Parse 'N2(g) + 3 H2(g) -> 2 NH3(g)' into [(species, coeff), ...]."""
    if "->" not in equation:
        raise ChemFluxError("equation must contain '->'", "INVALID_INPUT",
                            'Example: "N2(g) + 3 H2(g) -> 2 NH3(g)"')
    left, right = equation.split("->", 1)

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
def cell_potential(cathode: str, anode: str,
                   Q: float = 1.0, temperature_k: float = T_STANDARD) -> dict:
    table = load_potentials()
    for couple in (cathode, anode):
        if couple not in table:
            raise ChemFluxError(
                f"unknown couple {couple!r}", "UNKNOWN_SPECIES",
                f"Available couples: {', '.join(sorted(table))}", status=404,
            )
    if Q <= 0 or temperature_k <= 0:
        raise ChemFluxError("Q and temperature_K must be positive",
                            "INVALID_INPUT", "Provide Q > 0 and T > 0 K.")
    e_cath = table[cathode]["E_V"]
    e_anod = table[anode]["E_V"]
    n_c = table[cathode]["n_electrons"]
    n_a = table[anode]["n_electrons"]
    n_cell = math.lcm(n_c, n_a)
    e0 = e_cath - e_anod
    is_nernst = abs(Q - 1.0) > 1e-12 or abs(temperature_k - T_STANDARD) > 1e-6
    e_actual = e0 - (R_GAS * temperature_k / (n_cell * FARADAY)) * math.log(Q)
    dg_kj = -n_cell * FARADAY * e_actual / 1000.0
    return {
        "cathode": cathode,
        "anode": anode,
        "n_electrons": n_cell,
        "E0_cell_V": round(e0, 4),
        "E_cell_V": round(e_actual, 4),
        "dG_kJ_mol": round(dg_kj, 2),
        "spontaneous": e_actual > 0,
        "temperature_K": round(temperature_k, 2),
        "Q": Q,
        "method": (
            f"Nernst equation: E = E0 - (RT/(nF)) ln Q (n = {n_cell}, T = {temperature_k:.2f} K)"
            if is_nernst
            else "E(cell) = E(cathode) - E(anode), standard states 298 K"
        ),
        "source": table[cathode]["source"],
        "confidence": "high" if table[cathode]["confidence"] == table[anode][
            "confidence"] == "high" else "medium",
    }


def load_indicators(csv_path: Path = DATA / "indicators.csv") -> list[dict]:
    """Load acid-base indicators and their pH transition ranges from CSV."""
    rows: list[dict] = []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not (row.get("indicator") or "").strip():
                continue
            rows.append({
                "indicator": row["indicator"].strip(),
                "low": float(row["low"]),
                "high": float(row["high"]),
                "acid_color": row["acid_color"].strip(),
                "base_color": row["base_color"].strip(),
                "acid_name": row["acid_name"].strip(),
                "base_name": row["base_name"].strip(),
                "source": row["source"].strip(),
            })
    return rows


def _solve_titration_ph(conc_analyte: float, vol_analyte_ml: float,
                        conc_titrant: float, vol_titrant_ml: float,
                        pkas: list[float] | None,
                        analyte_type: str = "acid") -> float:
    """Exact charge-balance pH at titrant volume vol_titrant_ml.

    analyte_type='acid': strong or polyprotic weak acid titrated by strong monoprotic base (NaOH).
    analyte_type='base': strong or monoprotic weak base (pkas=[pKa of conjugate acid BH+]) titrated by strong acid (HCl).
    """
    v_tot = vol_analyte_ml + vol_titrant_ml
    ca = conc_analyte * vol_analyte_ml / v_tot
    ct = conc_titrant * vol_titrant_ml / v_tot

    def residual(log_h: float) -> float:
        h = 10.0 ** log_h
        if analyte_type == "base":
            if not pkas:
                cation_charge = ca
            else:
                ka = 10.0 ** (-pkas[0])
                cation_charge = ca * (h / (h + ka))
            return h + cation_charge - (KW / h) - ct
        if not pkas:
            anion_charge = ca
        else:
            alphas = polyprotic_fractions(h, pkas)
            anion_charge = ca * sum(k * alphas[k] for k in range(1, len(alphas)))
        return h + ct - (KW / h) - anion_charge

    lo, hi = -15.5, 1.5
    for _ in range(85):
        mid = 0.5 * (lo + hi)
        if residual(mid) > 0.0:
            hi = mid
        else:
            lo = mid
    return -0.5 * (lo + hi)


def titration_curve(conc_acid: float, vol_acid_ml: float,
                    conc_titrant: float, pkas: list[float] | None = None,
                    max_vol_ml: float | None = None,
                    analyte_type: str = "acid") -> dict:
    """Exact charge-balance titration curve (pH(V) + |dpH/dV|) with equivalence points & indicators."""
    if conc_acid <= 0 or vol_acid_ml <= 0 or conc_titrant <= 0:
        raise ChemFluxError(
            "concentrations and analyte volume must be positive",
            "INVALID_INPUT",
            "Provide positive conc_acid (mol/L), vol_acid_ml (mL), and conc_titrant (mol/L).",
        )
    a_type = "base" if str(analyte_type).strip().lower() == "base" else "acid"
    clean_pkas = sorted(float(p) for p in pkas) if pkas else None
    if a_type == "base" and clean_pkas:
        clean_pkas = [clean_pkas[0]]
    n_protons = len(clean_pkas) if clean_pkas else 1
    v_eq_1 = conc_acid * vol_acid_ml / conc_titrant
    eq_vols = [k * v_eq_1 for k in range(1, n_protons + 1)]
    v_max = float(max_vol_ml) if max_vol_ml and float(max_vol_ml) > 0 else round(
        eq_vols[-1] * (1.8 if n_protons == 1 else 1.35), 2
    )

    grid: set[float] = {0.0, v_max}
    for i in range(1, 81):
        grid.add(round(v_max * i / 80.0, 4))
    for veq in eq_vols:
        for delta in (-2.0, -1.0, -0.5, -0.25, -0.1, -0.04, -0.01, 0.0,
                      0.01, 0.04, 0.1, 0.25, 0.5, 1.0, 2.0):
            v = veq + delta
            if 0.0 <= v <= v_max:
                grid.add(round(v, 4))
        vhalf = veq - 0.5 * v_eq_1
        if 0.0 <= vhalf <= v_max:
            grid.add(round(vhalf, 4))

    vols = sorted(grid)
    phs = [_solve_titration_ph(conc_acid, vol_acid_ml, conc_titrant, v, clean_pkas, a_type) for v in vols]
    curve = [[round(v, 3), round(p, 3)] for v, p in zip(vols, phs)]

    deriv: list[list[float]] = []
    for i in range(1, len(vols) - 1):
        dv = vols[i + 1] - vols[i - 1]
        if dv > 1e-6:
            dph_dv = abs((phs[i + 1] - phs[i - 1]) / dv)
            deriv.append([round(vols[i], 3), round(min(dph_dv, 25.0), 3)])

    indicators = load_indicators()
    eq_points: list[dict] = []
    half_eq_points: list[dict] = []
    for idx, veq in enumerate(eq_vols, start=1):
        ph_eq = _solve_titration_ph(conc_acid, vol_acid_ml, conc_titrant, veq, clean_pkas, a_type)
        matched_ind = [
            ind for ind in indicators
            if (ind["low"] - 0.8) <= ph_eq <= (ind["high"] + 0.8)
        ]
        matched_ind.sort(key=lambda ind: abs(0.5 * (ind["low"] + ind["high"]) - ph_eq))
        eq_points.append({
            "index": idx,
            "volume_mL": round(veq, 3),
            "ph": round(ph_eq, 3),
            "indicators": matched_ind,
        })
        if clean_pkas:
            vhalf = (idx - 0.5) * v_eq_1
            ph_half = _solve_titration_ph(conc_acid, vol_acid_ml, conc_titrant, vhalf, clean_pkas, a_type)
            half_eq_points.append({
                "index": idx,
                "volume_mL": round(vhalf, 3),
                "ph": round(ph_half, 3),
                "pka": clean_pkas[idx - 1],
            })

    if a_type == "base":
        label = "base forte (titrée par HCl)" if not clean_pkas else "base faible (titrée par HCl)"
    else:
        label = "acide fort" if not clean_pkas else (
            "monoacide faible" if n_protons == 1 else f"polyacide faible (H{n_protons}A)"
        )

    return {
        "analyte_type": a_type,
        "acid_type": label,
        "initial_ph": round(phs[0], 3),
        "conc_acid_M": conc_acid,
        "vol_acid_mL": vol_acid_ml,
        "conc_titrant_M": conc_titrant,
        "pkas": clean_pkas or [],
        "equivalence_points": eq_points,
        "half_equivalence_points": half_eq_points,
        "all_indicators": indicators,
        "curve": curve,
        "derivative_curve": deriv,
        "method": "Bilan de charges exact avec Kw = 1.0e-14 (bissection logarithmique + grille adaptative aux équivalences)",
        "source": "Bilan de charges exact ; zones de virage des indicateurs : data/indicators.csv (RSC / UW-Madison / LibreTexts)",
        "confidence": "high",
    }

