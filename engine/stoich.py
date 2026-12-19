"""Stoichiometry engine: exact equation balancer, molar mass, limiting reagent.

Uses exact rational Gaussian elimination (fractions.Fraction) over element +
charge conservation — zero floating-point drift, zero external dependencies.
Atomic weights follow IUPAC 2021 standard atomic weights.
"""
import math
import re
from fractions import Fraction

from core.errors import ChemFluxError

# IUPAC 2021 standard atomic weights (g/mol)
ATOMIC_WEIGHTS: dict[str, float] = {
    "H": 1.008, "He": 4.0026, "Li": 6.94, "Be": 9.0122, "B": 10.81,
    "C": 12.011, "N": 14.007, "O": 15.999, "F": 18.998, "Ne": 20.180,
    "Na": 22.990, "Mg": 24.305, "Al": 26.982, "Si": 28.085, "P": 30.974,
    "S": 32.06, "Cl": 35.45, "Ar": 39.95, "K": 39.098, "Ca": 40.078,
    "Sc": 44.956, "Ti": 47.867, "V": 50.942, "Cr": 51.996, "Mn": 54.938,
    "Fe": 55.845, "Co": 58.933, "Ni": 58.693, "Cu": 63.546, "Zn": 65.38,
    "Ga": 69.723, "Ge": 72.630, "As": 74.922, "Se": 78.971, "Br": 79.904,
    "Kr": 83.798, "Rb": 85.468, "Sr": 87.62, "Y": 88.906, "Zr": 91.224,
    "Mo": 95.95, "Ag": 107.868, "Cd": 112.414, "Sn": 118.710, "Sb": 121.760,
    "I": 126.904, "Xe": 131.293, "Cs": 132.905, "Ba": 137.327, "W": 183.84,
    "Pt": 195.084, "Au": 196.967, "Hg": 200.592, "Pb": 207.2, "Bi": 208.980,
    "U": 238.029,
}

_TOKEN_RE = re.compile(r"([A-Z][a-z]*|\(|\)|\[|\]|\d+)")
_PHASE_RE = re.compile(r"\((?:g|l|s|aq)\)$")
_CHARGE_EXPLICIT_RE = re.compile(r"(?:\^(\d*)([+-])|\((\d*)([+-])\))$")
_CHARGE_BARE_RE = re.compile(r"(\d*)([+-])$")
_SINGLE_ELEM_RE = re.compile(r"^[A-Z][a-z]*$")


def parse_formula(formula: str) -> tuple[dict[str, int], int]:
    """Parse a chemical formula into (element_counts, net_charge).

    Supports parentheses/brackets, hydrates (CuSO4.5H2O), phases (aq/g/l/s),
    and trailing ionic charges (Fe3+, MnO4-, SO4(2-), Cr2O7^2-).
    """
    raw = formula.strip()
    if not raw:
        raise ChemFluxError("empty formula", "INVALID_INPUT",
                            "Provide a chemical formula, e.g. Ca(OH)2 or Fe2O3.")
    clean = _PHASE_RE.sub("", raw).strip()

    # Extract trailing charge if present
    charge = 0
    m_exp = _CHARGE_EXPLICIT_RE.search(clean)
    if m_exp:
        mag_str = m_exp.group(1) or m_exp.group(3) or "1"
        sign_str = m_exp.group(2) or m_exp.group(4)
        charge = int(mag_str) * (1 if sign_str == "+" else -1)
        clean = clean[:m_exp.start()].strip()
    else:
        m_bare = _CHARGE_BARE_RE.search(clean)
        if m_bare:
            prefix = clean[:m_bare.start()].strip()
            mag_str, sign_str = m_bare.group(1), m_bare.group(2)
            if mag_str and _SINGLE_ELEM_RE.match(prefix):
                charge = int(mag_str) * (1 if sign_str == "+" else -1)
                clean = prefix
            else:
                charge = 1 if sign_str == "+" else -1
                clean = clean[:-1].strip()

    # Handle hydrate dot notation e.g. CuSO4.5H2O or CuSO4·5H2O
    parts = re.split(r"[.·]", clean)
    total: dict[str, int] = {}
    for part in parts:
        part = part.strip()
        if not part:
            continue
        m_mult = re.match(r"^(\d+)(.+)$", part)
        mult = int(m_mult.group(1)) if m_mult else 1
        body = m_mult.group(2) if m_mult else part
        sub = _parse_group(body)
        for el, cnt in sub.items():
            total[el] = total.get(el, 0) + cnt * mult

    if not total:
        raise ChemFluxError(f"could not parse formula {formula!r}",
                            "INVALID_INPUT",
                            "Use standard element symbols, e.g. H2SO4, Fe(NO3)3.")
    return total, charge


def _parse_group(body: str) -> dict[str, int]:
    tokens = _TOKEN_RE.findall(body)
    if "".join(tokens) != body:
        raise ChemFluxError(f"invalid characters in formula {body!r}",
                            "INVALID_INPUT",
                            "Check element capitalization (e.g. NaCl, not nacl).")
    stack: list[dict[str, int]] = [{}]
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("(", "["):
            stack.append({})
            i += 1
        elif tok in (")", "]"):
            if len(stack) < 2:
                raise ChemFluxError(f"unmatched {tok!r} in {body!r}",
                                    "INVALID_INPUT", "Check parentheses.")
            top = stack.pop()
            mult = 1
            if i + 1 < len(tokens) and tokens[i + 1].isdigit():
                mult = int(tokens[i + 1])
                i += 1
            for el, cnt in top.items():
                stack[-1][el] = stack[-1].get(el, 0) + cnt * mult
            i += 1
        elif tok[0].isupper():
            if tok not in ATOMIC_WEIGHTS:
                raise ChemFluxError(f"unknown element {tok!r} in {body!r}",
                                    "INVALID_INPUT",
                                    "Use standard IUPAC element symbols.")
            mult = 1
            if i + 1 < len(tokens) and tokens[i + 1].isdigit():
                mult = int(tokens[i + 1])
                i += 1
            stack[-1][tok] = stack[-1].get(tok, 0) + mult
            i += 1
        else:
            raise ChemFluxError(f"unexpected token {tok!r} in {body!r}",
                                "INVALID_INPUT", "Check formula syntax.")
    if len(stack) != 1:
        raise ChemFluxError(f"unclosed bracket in {body!r}",
                            "INVALID_INPUT", "Check parentheses.")
    return stack[0]


def molar_mass(formula: str) -> dict:
    """Compute molar mass (g/mol) and elemental mass percent composition."""
    counts, charge = parse_formula(formula)
    total_mass = sum(ATOMIC_WEIGHTS[el] * n for el, n in counts.items())
    composition = {
        el: {
            "count": n,
            "mass_g_mol": round(ATOMIC_WEIGHTS[el] * n, 4),
            "percent": round(100.0 * ATOMIC_WEIGHTS[el] * n / total_mass, 2),
        }
        for el, n in sorted(counts.items())
    }
    return {
        "formula": formula.strip(),
        "molar_mass_g_mol": round(total_mass, 4),
        "charge": charge,
        "composition": composition,
        "method": "exact sum of IUPAC 2021 standard atomic weights",
        "source": "IUPAC 2021 Standard Atomic Weights",
        "confidence": "high",
    }


def _nullspace_1d(matrix: list[list[Fraction]]) -> list[Fraction]:
    """Compute a 1D nullspace basis vector via exact rational RREF."""
    if not matrix or not matrix[0]:
        raise ChemFluxError("empty stoichiometry matrix", "INVALID_INPUT")
    rows = [list(r) for r in matrix]
    n_rows, n_cols = len(rows), len(rows[0])
    pivot_cols: list[int] = []
    r = 0
    for c in range(n_cols):
        pivot = next((i for i in range(r, n_rows) if rows[i][c] != 0), None)
        if pivot is None:
            continue
        rows[r], rows[pivot] = rows[pivot], rows[r]
        pv = rows[r][c]
        rows[r] = [v / pv for v in rows[r]]
        for i in range(n_rows):
            if i != r and rows[i][c] != 0:
                factor = rows[i][c]
                rows[i] = [rows[i][j] - factor * rows[r][j] for j in range(n_cols)]
        pivot_cols.append(c)
        r += 1
        if r == n_rows:
            break

    free_cols = [c for c in range(n_cols) if c not in pivot_cols]
    if len(free_cols) == 0:
        raise ChemFluxError(
            "equation cannot be balanced (no non-trivial solution)",
            "NO_PREDICTION",
            "Check that all elements and charges appear on both sides.",
        )
    if len(free_cols) > 1:
        raise ChemFluxError(
            "equation is underdetermined (multiple independent reactions)",
            "NO_PREDICTION",
            "Split into separate reactions with a unique stoichiometric ratio.",
        )
    free = free_cols[0]
    vec = [Fraction(0)] * n_cols
    vec[free] = Fraction(1)
    for row_idx, pc in enumerate(pivot_cols):
        vec[pc] = -rows[row_idx][free]
    return vec


def _split_species(side: str) -> list[str]:
    """Split 'Fe + O2' into ['Fe', 'O2'] while preserving ionic charges like Fe3+."""
    # Split on '+' surrounded by whitespace, or '+' followed by a space/uppercase after a non-digit/non-paren
    tokens = re.split(r"\s+\+\s+", side.strip())
    out = []
    for tok in tokens:
        t = tok.strip()
        # strip any user-supplied leading stoichiometric coefficient
        t = re.sub(r"^\d+\s+", "", t)
        if t:
            out.append(t)
    return out


def balance_equation(equation: str) -> dict:
    """Balance an unbalanced chemical equation (supports redox/ionic charges)."""
    sep = next((s for s in ("->", "→", "=") if s in equation), None)
    if sep is None:
        raise ChemFluxError(
            "equation must contain '->' or '='", "INVALID_INPUT",
            'Example: "Fe + O2 -> Fe2O3" or "KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2"',
        )
    lhs_str, rhs_str = equation.split(sep, 1)
    reactants = _split_species(lhs_str)
    products = _split_species(rhs_str)
    if not reactants or not products:
        raise ChemFluxError("both reactants and products are required",
                            "INVALID_INPUT", 'Example: "C3H8 + O2 -> CO2 + H2O"')

    parsed_r = [parse_formula(sp) for sp in reactants]
    parsed_p = [parse_formula(sp) for sp in products]
    elements = sorted({el for counts, _ in (parsed_r + parsed_p) for el in counts})
    has_charge = any(q != 0 for _, q in (parsed_r + parsed_p))

    matrix: list[list[Fraction]] = []
    for el in elements:
        row = [Fraction(c.get(el, 0)) for c, _ in parsed_r] + \
              [Fraction(-c.get(el, 0)) for c, _ in parsed_p]
        matrix.append(row)
    if has_charge:
        matrix.append(
            [Fraction(q) for _, q in parsed_r] + [Fraction(-q) for _, q in parsed_p]
        )

    vec = _nullspace_1d(matrix)
    # Clear denominators to smallest positive integers
    lcm_den = 1
    for v in vec:
        lcm_den = math.lcm(lcm_den, v.denominator)
    ints = [int(v * lcm_den) for v in vec]
    if ints[0] < 0:
        ints = [-x for x in ints]
    g = 0
    for x in ints:
        g = math.gcd(g, abs(x))
    if g > 1:
        ints = [x // g for x in ints]

    if any(x <= 0 for x in ints):
        raise ChemFluxError(
            "equation cannot be balanced with positive coefficients",
            "NO_PREDICTION",
            "Check that reactants and products are on the correct sides.",
        )

    r_coeffs = ints[:len(reactants)]
    p_coeffs = ints[len(reactants):]

    def fmt_side(sps: list[str], cs: list[int]) -> str:
        return " + ".join(f"{c} {s}" if c != 1 else s for s, c in zip(sps, cs))

    balanced = f"{fmt_side(reactants, r_coeffs)} -> {fmt_side(products, p_coeffs)}"
    species_info = []
    for side_name, sps, cs in (("reactant", reactants, r_coeffs),
                               ("product", products, p_coeffs)):
        for sp, c in zip(sps, cs):
            mm = molar_mass(sp)["molar_mass_g_mol"]
            species_info.append({
                "side": side_name,
                "species": sp,
                "coefficient": c,
                "molar_mass_g_mol": mm,
            })

    return {
        "input_equation": equation.strip(),
        "balanced_equation": balanced,
        "reactants": dict(zip(reactants, r_coeffs)),
        "products": dict(zip(products, p_coeffs)),
        "species": species_info,
        "elements_conserved": elements,
        "charge_conserved": has_charge,
        "method": "exact rational Gaussian elimination (RREF) over element and charge conservation",
        "source": "stoichiometric conservation law + IUPAC 2021 atomic weights",
        "confidence": "high",
    }


def limiting_reagent(equation: str, amounts_g: dict[str, float]) -> dict:
    """Balance equation and compute limiting reagent, excess, and theoretical yields."""
    bal = balance_equation(equation)
    reactant_data = [s for s in bal["species"] if s["side"] == "reactant"]
    product_data = [s for s in bal["species"] if s["side"] == "product"]

    extents = []
    for r in reactant_data:
        sp = r["species"]
        if sp not in amounts_g:
            raise ChemFluxError(
                f"missing mass (g) for reactant {sp!r}", "INVALID_INPUT",
                f"Provide masses in grams for all reactants: {[x['species'] for x in reactant_data]}",
            )
        mass = float(amounts_g[sp])
        if mass < 0:
            raise ChemFluxError(f"negative mass for {sp!r}", "INVALID_INPUT",
                                "Provide non-negative masses in grams.")
        moles = mass / r["molar_mass_g_mol"]
        extents.append((moles / r["coefficient"], sp, moles, mass, r))

    xi_max = min(e[0] for e in extents)
    limiting = [e[1] for e in extents if abs(e[0] - xi_max) <= 1e-12 * max(1.0, xi_max)]

    reactants_out = []
    for ext, sp, moles, mass, r in extents:
        consumed_mol = xi_max * r["coefficient"]
        leftover_mol = max(moles - consumed_mol, 0.0)
        reactants_out.append({
            "species": sp,
            "initial_g": round(mass, 4),
            "initial_mol": round(moles, 6),
            "consumed_mol": round(consumed_mol, 6),
            "excess_mol": round(leftover_mol, 6),
            "excess_g": round(leftover_mol * r["molar_mass_g_mol"], 4),
            "is_limiting": sp in limiting,
        })

    products_out = []
    for p in product_data:
        formed_mol = xi_max * p["coefficient"]
        products_out.append({
            "species": p["species"],
            "theoretical_mol": round(formed_mol, 6),
            "theoretical_g": round(formed_mol * p["molar_mass_g_mol"], 4),
            "molar_mass_g_mol": p["molar_mass_g_mol"],
        })

    return {
        "balanced_equation": bal["balanced_equation"],
        "limiting_reagent": limiting[0] if len(limiting) == 1 else ", ".join(limiting),
        "max_extent_mol": round(xi_max, 6),
        "reactants": reactants_out,
        "products": products_out,
        "method": "exact stoichiometric balancing + molar limiting-reagent analysis",
        "source": "stoichiometric conservation law + IUPAC 2021 atomic weights",
        "confidence": "high",
    }
