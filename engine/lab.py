"""Virtual lab: mixtures, neutralisation, buffers, coupled precipitation, titration.

Constant 298.15 K, ideal dilute solutions (activity coefficients = 1).
pH and precipitation are solved self-consistently: salts are evaluated in
ascending Ksp order (least soluble precipitates first), and hydroxide solids
couple with the equilibrium [OH-] from the exact charge balance.
"""
import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

from core.errors import ChemFluxError
from engine import equilibrium as eq

DATA = Path(__file__).resolve().parent.parent / "data"
KW = 1.0e-14


def load_species(csv_path: Path = DATA / "species.csv") -> dict[str, dict]:
    out = {}
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not row.get("species"):
                continue
            diss = {}
            if (row.get("dissociates_into") or "").strip():
                for part in row["dissociates_into"].split(","):
                    ion, n = part.strip().rsplit(":", 1)
                    diss[ion.strip()] = float(n)
            out[row["species"].strip()] = {
                "name": row["name"].strip(),
                "formula": row["formula"].strip(),
                "kind": row["kind"].strip(),
                "dissociates_into": diss,
                "pka_link": (row.get("pka_link") or "").strip() or None,
                "confidence": row["confidence"].strip(),
                "source": row["source"].strip(),
            }
    return out


@dataclass
class Mixture:
    volume_l: float
    moles: dict = field(default_factory=dict)   # species_id -> analytical moles

    @classmethod
    def from_request(cls, payload: dict) -> "Mixture":
        volume = float(payload.get("volume_l", 1.0))
        if volume <= 0:
            raise ChemFluxError("volume_l must be positive", "INVALID_INPUT",
                                "Mixtures need a positive volume in litres.")
        moles: dict[str, float] = {}
        for item in payload.get("contents", []):
            moles[item["species"]] = moles.get(item["species"], 0.0) + \
                float(item["moles"])
        return cls(volume_l=volume, moles=moles)

    def concentrations(self) -> dict[str, float]:
        return {sp: n / self.volume_l for sp, n in self.moles.items() if n > 0}

    def mixed_with(self, other: "Mixture") -> "Mixture":
        moles = dict(self.moles)
        for sp, n in other.moles.items():
            moles[sp] = moles.get(sp, 0.0) + n
        return Mixture(volume_l=self.volume_l + other.volume_l, moles=moles)


def ions_of(mixture: Mixture, registry: dict[str, dict]) -> dict[str, float]:
    """Dissociate every analytical species into ions (moles)."""
    ions: dict[str, float] = {}
    for sp, n in mixture.moles.items():
        entry = registry.get(sp)
        if entry is None:
            raise ChemFluxError(
                f"unknown lab species {sp!r}", "UNKNOWN_SPECIES",
                f"Available: {', '.join(sorted(registry))}", status=404,
            )
        if not entry["dissociates_into"]:
            continue
        for ion, factor in entry["dissociates_into"].items():
            ions[ion] = ions.get(ion, 0.0) + factor * n
    return ions


ION_CHARGE = {
    "Na+(aq)": 1, "K+(aq)": 1, "Ag+(aq)": 1, "Ba2+(aq)": 2, "Ca2+(aq)": 2,
    "Pb2+(aq)": 2, "Mg2+(aq)": 2, "Fe3+(aq)": 3, "Cl-(aq)": -1,
    "Br-(aq)": -1, "I-(aq)": -1, "F-(aq)": -1, "NO3-(aq)": -1,
    "SO4(2-)(aq)": -2, "CO3(2-)(aq)": -2,
}


def _weak_systems(analytical_moles, ions, registry):
    """One entry per weak acid present as the acid, its salt, or both."""
    systems = []
    for sp, entry in registry.items():
        if entry["kind"] != "weak_acid":
            continue
        anion = next((i for i in entry["dissociates_into"]
                      if i not in ("H+(aq)", "OH-(aq)")), None)
        acid = analytical_moles.get(sp, 0.0)
        salt = ions.get(anion, 0.0)
        if acid + salt <= 0:
            continue
        if not entry["pka_link"]:
            raise ChemFluxError(f"no pKa for {sp}", "MISSING_DATA",
                                "Add a numeric pka_link in data/species.csv.")
        systems.append({"acid": sp, "anion": anion, "total": acid + salt,
                        "salt": salt, "added_acid": acid,
                        "ka": 10 ** -float(entry["pka_link"])})
    return systems


def solve_solution(analytical_moles, ions, volume_l, registry):
    """pH and equilibrium concentrations from one charge balance:
    sum(z c, strong ions) + [H+] - Kw/[H+] - sum(C Ka/(Ka + [H+])) = 0.
    Strong-acid H+ and strong-base OH- enter through their counter-ions."""
    systems = _weak_systems(analytical_moles, ions, registry)
    weak_anions = {s["anion"] for s in systems}
    spectators = {i: n / volume_l for i, n in ions.items()
                  if i not in ("H+(aq)", "OH-(aq)") and i not in weak_anions}
    unknown = [i for i in spectators if i not in ION_CHARGE]
    if unknown:
        raise ChemFluxError(f"no charge defined for {unknown}", "MISSING_DATA",
                            "Add the ion to ION_CHARGE in engine/lab.py.")
    strong = sum(ION_CHARGE[i] * c for i, c in spectators.items())

    def balance(h):
        return strong + h - KW / h - sum(
            s["total"] / volume_l * s["ka"] / (s["ka"] + h) for s in systems)

    lo, hi = -16.0, 2.0          # bisection on log10[H+]
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if balance(10 ** mid) > 0:
            hi = mid
        else:
            lo = mid
    h = 10 ** (0.5 * (lo + hi))
    concentrations = {i: c for i, c in spectators.items() if c > 1e-15}
    concentrations["H+(aq)"] = h
    concentrations["OH-(aq)"] = KW / h
    for s in systems:
        total = s["total"] / volume_l
        concentrations[s["anion"]] = total * s["ka"] / (s["ka"] + h)
        concentrations[s["acid"] + "(aq)"] = total * h / (s["ka"] + h)

    buffered = any(0.01 < s["ka"] / (s["ka"] + h) < 0.99 and
                   (s["salt"] > 0 or abs(strong) > 0) for s in systems)
    ph = {"ph": round(-math.log10(h), 3),
          "method": "exact charge balance (Kw, strong ions, weak-acid Ka)"
                    + ("; ideal-solution buffer" if buffered else ""),
          "confidence": "medium" if buffered else "high"}
    return ph, concentrations


def _solve_weak_base_h(conc_base: float, kb: float) -> float:
    """Exact [H+] for a weak base B- (conc C): B- + H2O <=> HB + OH-."""
    o = eq.solve_h_aq(conc_base, kb)
    return KW / o


# -------------------------------------------------------- precipitation ----
# compound -> (cation ion id, anion ion id, cation coeff, anion coeff)
KSP_ION_MAP = {
    "AgCl": ("Ag+(aq)", "Cl-(aq)", 1, 1),
    "AgBr": ("Ag+(aq)", "Br-(aq)", 1, 1),
    "AgI": ("Ag+(aq)", "I-(aq)", 1, 1),
    "PbCl2": ("Pb2+(aq)", "Cl-(aq)", 1, 2),
    "PbI2": ("Pb2+(aq)", "I-(aq)", 1, 2),
    "BaSO4": ("Ba2+(aq)", "SO4(2-)(aq)", 1, 1),
    "PbSO4": ("Pb2+(aq)", "SO4(2-)(aq)", 1, 1),
    "CaCO3": ("Ca2+(aq)", "CO3(2-)(aq)", 1, 1),
    "BaCO3": ("Ba2+(aq)", "CO3(2-)(aq)", 1, 1),
    "CaSO4": ("Ca2+(aq)", "SO4(2-)(aq)", 1, 1),
    "CaF2": ("Ca2+(aq)", "F-(aq)", 1, 2),
    "Mg(OH)2": ("Mg2+(aq)", "OH-(aq)", 1, 2),
    "Fe(OH)3": ("Fe3+(aq)", "OH-(aq)", 1, 3),
}


def precipitate(ion_moles: dict[str, float], volume_l: float,
                eq_oh_molar: float | None = None) -> tuple[list[dict], dict[str, float]]:
    """Remove ions that exceed Ksp, evaluating least-soluble salts first."""
    table = eq.load_ksp()
    # Sort by Ksp ascending so least-soluble salt (e.g. AgI before AgCl) wins
    ordered = sorted(
        ((comp, spec, table[comp]) for comp, spec in KSP_ION_MAP.items() if comp in table),
        key=lambda item: item[2]["ksp"],
    )
    events = []
    working = dict(ion_moles)
    if eq_oh_molar is not None and eq_oh_molar > 0:
        working["OH-(aq)"] = max(working.get("OH-(aq)", 0.0), eq_oh_molar * volume_l)

    for compound, (cat, an, nc, na), ksp_entry in ordered:
        if cat not in working or an not in working:
            continue
        if working[cat] <= 0 or working[an] <= 0:
            continue
        ksp = ksp_entry["ksp"]
        c_cat = working[cat] / volume_l
        c_an = working[an] / volume_l
        q = (c_cat ** nc) * (c_an ** na)
        if q <= ksp:
            continue

        def q_after(x: float) -> float:
            a = (working[cat] - nc * x) / volume_l
            b = (working[an] - na * x) / volume_l
            return max(a, 0.0) ** nc * max(b, 0.0) ** na

        max_x = min(working[cat] / nc, working[an] / na)
        lo, hi = 0.0, max_x
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if q_after(mid) > ksp:
                lo = mid
            else:
                hi = mid
        x = 0.5 * (lo + hi)
        if x <= 1e-15:
            continue
        working[cat] -= nc * x
        working[an] -= na * x
        events.append({
            "precipitate": compound,
            "moles_precipitated": round(x, 9),
            "ksp": ksp,
            "source": ksp_entry["source"],
            "confidence": ksp_entry["confidence"],
        })
    return events, working


# ---------------------------------------------------------------- state ----
def lab_state(mixture: Mixture, registry: dict[str, dict]) -> dict:
    ion_moles = ions_of(mixture, registry)
    # strong acid and base neutralise before any hydroxide can precipitate
    water = min(ion_moles.get("H+(aq)", 0.0), ion_moles.get("OH-(aq)", 0.0))
    for ion in ("H+(aq)", "OH-(aq)"):
        if ion in ion_moles:
            ion_moles[ion] -= water

    # First pass: solve precipitation in ascending Ksp order
    precip_events, ion_moles_after = precipitate(ion_moles, mixture.volume_l)
    ph_info, concentrations = solve_solution(mixture.moles, ion_moles_after,
                                             mixture.volume_l, registry)

    # Second pass: check if equilibrium [OH-] triggers additional hydroxide precipitation
    oh_eq = concentrations.get("OH-(aq)", 0.0)
    if oh_eq > 0 and any(cat in ion_moles_after and ion_moles_after[cat] > 0
                         for cat in ("Mg2+(aq)", "Fe3+(aq)")):
        extra_events, ion_moles_after = precipitate(
            ion_moles_after, mixture.volume_l, eq_oh_molar=oh_eq)
        if extra_events:
            merged: dict[str, dict] = {e["precipitate"]: dict(e) for e in precip_events}
            for ev in extra_events:
                name = ev["precipitate"]
                if name in merged:
                    merged[name]["moles_precipitated"] = round(
                        merged[name]["moles_precipitated"] + ev["moles_precipitated"], 9)
                else:
                    merged[name] = ev
            precip_events = list(merged.values())
            ph_info, concentrations = solve_solution(
                mixture.moles, ion_moles_after, mixture.volume_l, registry)

    return {
        "volume_l": mixture.volume_l,
        "analytical_species": {sp: round(n, 9)
                               for sp, n in mixture.moles.items() if n > 0},
        "ions_M": {ion: f"{c:.4e}"
                   for ion, c in sorted(concentrations.items()) if c > 0},
        "ph": ph_info,
        "precipitates": precip_events,
        "temperature_K": 298.15,
        "method_note": "ideal dilute solutions, 298.15 K, ascending-Ksp coupled precipitation",
    }


# ------------------------------------------------------------- titration ----
def titrate(analyte: dict, titrant: dict, increments: int = 20) -> dict:
    """Add titrant stepwise to the analyte and return the pH curve."""
    registry = load_species()
    base_mixture = Mixture.from_request(analyte)
    titrant_species = titrant["species"]
    titrant_entry = registry.get(titrant_species)
    if titrant_entry is None or titrant_entry["kind"] not in ("strong_base",
                                                              "strong_acid"):
        raise ChemFluxError(
            f"titrant {titrant_species!r} must be a strong acid or strong base",
            "INVALID_INPUT",
            "Use e.g. NaOH (1 M) or HCl (1 M) as the titrant.",
        )
    titrant_conc = float(titrant["concentration_M"])
    if titrant_conc <= 0:
        raise ChemFluxError("titrant concentration must be positive",
                            "INVALID_INPUT", "Use a positive molarity.")

    ions = ions_of(base_mixture, registry)
    if titrant_entry["kind"] == "strong_base":
        target = ions.get("H+(aq)", 0.0) + sum(
            n for sp, n in base_mixture.moles.items()
            if registry[sp]["kind"] == "weak_acid")
        factor = titrant_entry["dissociates_into"].get("OH-(aq)", 1.0)
    else:
        target = ions.get("OH-(aq)", 0.0)
        factor = titrant_entry["dissociates_into"].get("H+(aq)", 1.0)
    v_eq = (target / factor) / titrant_conc if target > 0 else 0.0

    curve = []
    if v_eq > 0:
        step = v_eq / 10.0
        v_total = step * increments
    else:
        v_total = base_mixture.volume_l * 0.2
        step = v_total / increments
    for i in range(increments + 1):
        v_added = step * i
        titrant_mix = Mixture(volume_l=v_added,
                              moles={titrant_species: titrant_conc * v_added})
        state = lab_state(base_mixture.mixed_with(titrant_mix), registry)
        curve.append({
            "volume_added_l": round(v_added, 6),
            "ph": state["ph"].get("ph") if "ph" in state["ph"] else None,
        })
    return {
        "curve": curve,
        "equivalence_volume_l": round(v_eq, 6),
        "titrant": titrant_species,
        "titrant_concentration_M": titrant_conc,
        "method": "iterative mixing with the exact lab pH solver",
    }
