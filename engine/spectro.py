"""Multi-Modal Spectroscopy engine: IR, 1H NMR, and High-Resolution Mass Spectrometry (HRMS / EI-MS).

1. IR: SMARTS functional-group band predictor against Silverstein 8e (data/ir_bands.csv)
   + Lorentzian Beer-Lambert 4000 -> 400 cm^-1 transmittance synthesizer.
2. 1H NMR: RDKit topological symmetry grouping (CanonicalRankAtoms) + SMARTS proton
   environment shifts (data/nmr_shifts.csv, Silverstein 8e / Pretsch 4e) + vicinal 3J
   (n+1) splitting multiplicity + 400 MHz Pascal-triangle Lorentzian spectrum (12 -> 0 ppm).
3. MS: Exact monoisotopic mass, DBE/IHD, Nitrogen Rule, ESI adducts ([M+H]+, [M+Na]+,
   [M-H]-), exact polynomial-convolution isotopic envelope (IUPAC 2021 abundances),
   and SMARTS-detected EI-MS diagnostic fragment ions / neutral losses.
"""
import csv
import dataclasses
import math
from collections import Counter
from pathlib import Path

from core.result import no_prediction

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_IR_CSV = DATA_DIR / "ir_bands.csv"
DEFAULT_NMR_CSV = DATA_DIR / "nmr_shifts.csv"
DEFAULT_C13_CSV = DATA_DIR / "c13_shifts.csv"

INTENSITY_ABSORBANCE = {
    "forte": 1.65,
    "moyenne": 0.90,
    "variable": 0.65,
    "faible": 0.35,
}

# IUPAC 2021 representative isotopic compositions: element -> [(delta_mass_int, rel_abundance), ...]
ISOTOPE_ABUNDANCES: dict[str, list[tuple[int, float]]] = {
    "C": [(0, 0.9893), (1, 0.0107)],
    "H": [(0, 0.999885), (1, 0.000115)],
    "N": [(0, 0.99636), (1, 0.00364)],
    "O": [(0, 0.99757), (1, 0.00038), (2, 0.00205)],
    "F": [(0, 1.0)],
    "P": [(0, 1.0)],
    "S": [(0, 0.9499), (1, 0.0075), (2, 0.0425)],
    "Cl": [(0, 0.7576), (2, 0.2424)],
    "Br": [(0, 0.5069), (2, 0.4931)],
    "I": [(0, 1.0)],
    "Si": [(0, 0.92223), (1, 0.04685), (2, 0.03092)],
}

PROTON_MASS = 1.00727647
NA_ION_MASS = 22.989218

# Pascal triangle coefficients for n+1 multiplet rendering
PASCAL_WEIGHTS: dict[str, list[float]] = {
    "s": [1.0],
    "br s": [1.0],
    "d": [0.5, 0.5],
    "t": [0.25, 0.5, 0.25],
    "q": [0.125, 0.375, 0.375, 0.125],
    "quint": [0.0625, 0.25, 0.375, 0.25, 0.0625],
    "sext": [0.03125, 0.15625, 0.3125, 0.3125, 0.15625, 0.03125],
    "sept": [0.015625, 0.09375, 0.234375, 0.3125, 0.234375, 0.09375, 0.015625],
    "dd": [0.25, 0.25, 0.25, 0.25],
    "m": [0.12, 0.28, 0.40, 0.28, 0.12],
}

# Diagnostic EI-MS neutral losses / fragment ions: (smarts, kind, value, label, rel_int)
EI_FRAGMENT_RULES: list[tuple[str, str, float, str, float]] = [
    ("c1ccccc1[OX2][CX3](=O)[CH3]", "loss", 42.0106, "[M - CH₂=C=O]⁺• (perte cétène, acétate d'aryle)", 82.0),
    ("[CX3](=O)[OX2H1]", "loss", 45.00, "[M - COOH]⁺ (clivage α acide carboxylique)", 48.0),
    ("[CX3](=O)[OX2H1]", "loss", 17.0027, "[M - OH]⁺ (perte hydroxyle)", 35.0),
    ("[OX2H1][CX4]", "loss", 18.0106, "[M - H₂O]⁺• (déshydratation alcool)", 62.0),
    ("[CX3](=O)[OX2][CH3]", "loss", 31.0184, "[M - OCH₃]⁺ (ester méthylique)", 58.0),
    ("[CX3](=O)[CH3]", "ion", 43.0184, "CH₃C≡O⁺ (ion acylium)", 75.0),
    ("c1ccccc1[CX3]=O", "ion", 105.0340, "C₆H₅C≡O⁺ (ion benzoyle)", 85.0),
    ("c1ccccc1[CH2,CH3]", "ion", 91.0548, "C₇H₇⁺ (ion tropylium)", 90.0),
    ("c1ccccc1", "ion", 77.0391, "C₆H₅⁺ (ion phényle)", 52.0),
    ("[CX3]=O", "loss", 27.9949, "[M - CO]⁺• (perte monoxyde de carbone)", 40.0),
    ("[CH3][#6]", "loss", 15.0235, "[M - CH₃]⁺ (clivage méthyle)", 44.0),
    ("[#6][Cl]", "loss", 34.9689, "[M - Cl]⁺ (perte radicalaire chlore)", 55.0),
    ("[#6][Br]", "loss", 78.9183, "[M - Br]⁺ (perte radicalaire brome)", 68.0),
]


@dataclasses.dataclass
class IRBand:
    band_id: str
    group_name: str
    mode: str
    smarts: str
    min_cm1: int
    max_cm1: int
    peak_cm1: int
    width_cm1: int
    intensity: str
    shape: str
    confidence: str
    source: str
    pattern: object = None


@dataclasses.dataclass
class NMRRule:
    shift_id: str
    group_name: str
    smarts: str
    min_ppm: float
    max_ppm: float
    center_ppm: float
    exchangeable: bool
    confidence: str
    source: str
    pattern: object = None


def load_ir_bands(csv_path: Path = DEFAULT_IR_CSV, compile_smarts: bool = True) -> list[IRBand]:
    """Load IR correlation bands from CSV; compile RDKit SMARTS when available."""
    Chem = None
    if compile_smarts:
        from rdkit import Chem as _Chem
        Chem = _Chem
    bands: list[IRBand] = []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not (row.get("band_id") or "").strip():
                continue
            pat = Chem.MolFromSmarts(row["smarts"].strip()) if Chem is not None else None
            bands.append(IRBand(
                band_id=row["band_id"].strip(),
                group_name=row["group_name"].strip(),
                mode=row["mode"].strip(),
                smarts=row["smarts"].strip(),
                min_cm1=int(row["min_cm1"]),
                max_cm1=int(row["max_cm1"]),
                peak_cm1=int(row["peak_cm1"]),
                width_cm1=int(row["width_cm1"]),
                intensity=row["intensity"].strip(),
                shape=row["shape"].strip(),
                confidence=row["confidence"].strip() or "medium",
                source=row["source"].strip(),
                pattern=pat,
            ))
    return bands


def load_nmr_rules(csv_path: Path = DEFAULT_NMR_CSV, compile_smarts: bool = True) -> list[NMRRule]:
    """Load 1H NMR correlation rules from CSV; compile RDKit SMARTS when available."""
    Chem = None
    if compile_smarts:
        from rdkit import Chem as _Chem
        Chem = _Chem
    rules: list[NMRRule] = []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not (row.get("shift_id") or "").strip():
                continue
            pat = Chem.MolFromSmarts(row["smarts"].strip()) if Chem is not None else None
            rules.append(NMRRule(
                shift_id=row["shift_id"].strip(),
                group_name=row["group_name"].strip(),
                smarts=row["smarts"].strip(),
                min_ppm=float(row["min_ppm"]),
                max_ppm=float(row["max_ppm"]),
                center_ppm=float(row["center_ppm"]),
                exchangeable=row["exchangeable"].strip().lower() == "true",
                confidence=row["confidence"].strip() or "medium",
                source=row["source"].strip(),
                pattern=pat,
            ))
    return rules


def synthesize_transmittance(matched_bands: list[dict],
                             start_cm1: int = 4000,
                             end_cm1: int = 400,
                             step_cm1: int = 20) -> list[list[float]]:
    """Generate a synthetic %T(nu) curve from 4000 down to 400 cm^-1."""
    points: list[list[float]] = []
    nu = start_cm1
    while nu >= end_cm1:
        absorbance = 0.0
        for b in matched_bands:
            amp = INTENSITY_ABSORBANCE.get(b["intensity"], 0.75)
            gamma = max(float(b["width_cm1"]) * 0.5, 8.0)
            delta = nu - float(b["peak_cm1"])
            absorbance += amp * (gamma * gamma) / (delta * delta + gamma * gamma)
        transmittance = 100.0 * math.pow(10.0, -absorbance)
        transmittance = max(2.0, min(99.5, transmittance))
        points.append([float(nu), round(transmittance, 2)])
        nu -= step_cm1
    return points


def _multiplicity_label(vicinal_groups: list[int], exchangeable: bool) -> str:
    """Apply the (n+1) vicinal coupling rule across symmetry-distinct neighbor proton groups."""
    if exchangeable:
        return "br s"
    if not vicinal_groups:
        return "s"
    if len(vicinal_groups) == 1:
        n = vicinal_groups[0]
        return {1: "d", 2: "t", 3: "q", 4: "quint", 5: "sext", 6: "sept"}.get(n, "m")
    if len(vicinal_groups) == 2 and vicinal_groups == [1, 1]:
        return "dd"
    return "m"


def synthesize_nmr_spectrum(signals: list[dict],
                            start_ppm: float = 12.0,
                            end_ppm: float = 0.0,
                            step_ppm: float = 0.025) -> list[list[float]]:
    """Generate a 400 MHz Lorentzian 1H NMR spectrum with Pascal multiplet splitting."""
    if not signals:
        return []
    n_steps = int(round((start_ppm - end_ppm) / step_ppm)) + 1
    xs = [round(start_ppm - i * step_ppm, 3) for i in range(n_steps)]
    ys = [0.0] * n_steps

    j_ppm = 7.0 / 400.0  # 7.0 Hz coupling at 400 MHz -> 0.0175 ppm
    for sig in signals:
        center = float(sig["shift_ppm"])
        integ = float(sig["integration"])
        mult = sig["multiplicity"]
        weights = PASCAL_WEIGHTS.get(mult, [1.0])
        gamma = 0.085 if mult == "br s" else 0.018
        k = len(weights)
        offsets = [(idx - (k - 1) / 2.0) * j_ppm for idx in range(k)]
        # Broad peaks have lower peak height for the same integral area
        height_scale = integ * (0.35 if mult == "br s" else 1.0)
        for i, x in enumerate(xs):
            val = 0.0
            for off, w in zip(offsets, weights):
                dx = x - (center + off)
                val += height_scale * w * (gamma * gamma) / (dx * dx + gamma * gamma)
            ys[i] += val

    peak_max = max(ys) if ys else 1.0
    if peak_max <= 0:
        peak_max = 1.0
    return [[x, round(100.0 * y / peak_max, 2)] for x, y in zip(xs, ys)]


def _convolve_isotopes(atom_counts: dict[str, int], max_offset: int = 4) -> list[tuple[int, float]]:
    """Exact polynomial convolution of natural isotope abundances up to M + max_offset."""
    dist = [0.0] * (max_offset + 1)
    dist[0] = 1.0
    for elem, count in atom_counts.items():
        if count <= 0:
            continue
        iso = ISOTOPE_ABUNDANCES.get(elem, [(0, 1.0)])
        if len(iso) == 1:
            continue
        # Repeated squaring on truncated polynomial of degree max_offset
        poly = [0.0] * (max_offset + 1)
        for dm, p in iso:
            if dm <= max_offset:
                poly[dm] += p

        def _mul(a: list[float], b: list[float]) -> list[float]:
            out = [0.0] * (max_offset + 1)
            for i in range(max_offset + 1):
                if a[i] == 0.0:
                    continue
                for j in range(max_offset + 1 - i):
                    out[i + j] += a[i] * b[j]
            return out

        base = poly
        exp = count
        while exp > 0:
            if exp & 1:
                dist = _mul(dist, base)
            base = _mul(base, base)
            exp >>= 1

    max_p = max(dist) if dist else 1.0
    if max_p <= 0:
        max_p = 1.0
    return [(k, round(100.0 * p / max_p, 2)) for k, p in enumerate(dist) if (100.0 * p / max_p) >= 0.05]


@dataclasses.dataclass
class C13Rule:
    shift_id: str
    group_name: str
    smarts: str
    min_ppm: float
    max_ppm: float
    center_ppm: float
    confidence: str
    source: str
    pattern: object = None


def load_c13_rules(csv_path: Path = DEFAULT_C13_CSV, compile_smarts: bool = True) -> list[C13Rule]:
    """Load 13C NMR correlation rules from CSV; compile RDKit SMARTS when available."""
    Chem = None
    if compile_smarts:
        from rdkit import Chem as _Chem
        Chem = _Chem
    rules: list[C13Rule] = []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not (row.get("shift_id") or "").strip():
                continue
            pat = Chem.MolFromSmarts(row["smarts"].strip()) if Chem is not None else None
            rules.append(C13Rule(
                shift_id=row["shift_id"].strip(),
                group_name=row["group_name"].strip(),
                smarts=row["smarts"].strip(),
                min_ppm=float(row["min_ppm"]),
                max_ppm=float(row["max_ppm"]),
                center_ppm=float(row["center_ppm"]),
                confidence=row["confidence"].strip() or "medium",
                source=row["source"].strip(),
                pattern=pat,
            ))
    return rules


class SpectroEngine:
    def __init__(self, ir_csv: Path = DEFAULT_IR_CSV,
                 nmr_csv: Path = DEFAULT_NMR_CSV,
                 c13_csv: Path = DEFAULT_C13_CSV):
        self.csv_path = Path(ir_csv)
        self.nmr_csv_path = Path(nmr_csv)
        self.c13_csv_path = Path(c13_csv)
        self.bands = load_ir_bands(self.csv_path, compile_smarts=True)
        self.nmr_rules = load_nmr_rules(self.nmr_csv_path, compile_smarts=True)
        self.c13_rules = load_c13_rules(self.c13_csv_path, compile_smarts=True)
        from rdkit import Chem
        self._ei_patterns = [
            (Chem.MolFromSmarts(smarts), kind, val, label, rel_int)
            for smarts, kind, val, label, rel_int in EI_FRAGMENT_RULES
        ]

    def predict_ir(self, mol) -> dict:
        matched: list[dict] = []
        for band in self.bands:
            if band.pattern is None:
                continue
            hits = mol.GetSubstructMatches(band.pattern)
            if not hits:
                continue
            matched.append({
                "band_id": band.band_id,
                "group_name": band.group_name,
                "mode": band.mode,
                "range_cm1": [band.min_cm1, band.max_cm1],
                "peak_cm1": band.peak_cm1,
                "width_cm1": band.width_cm1,
                "intensity": band.intensity,
                "shape": band.shape,
                "match_count": len(hits),
                "confidence": band.confidence,
                "source": band.source,
            })

        matched.sort(key=lambda b: b["peak_cm1"], reverse=True)
        if not matched:
            return {
                "bands": [],
                "spectrum": [],
                "prediction": no_prediction(
                    "no characteristic IR functional-group bands matched in data/ir_bands.csv",
                    "Correlation tables cover common organic functional groups (O-H, N-H, C=O, C-H, C≡N, C=C, NO2, C-O, C-X).",
                ),
                "method": "SMARTS functional-group correlation against Silverstein 8e IR tables",
                "confidence": "medium",
            }

        spectrum = synthesize_transmittance(matched)
        return {
            "bands": matched,
            "n_bands": len(matched),
            "spectrum": spectrum,
            "x_units": "cm^-1",
            "y_units": "%T (synthétique)",
            "method": "SMARTS functional-group correlation + Lorentzian Beer-Lambert synthesis (4000–400 cm^-1)",
            "source": "Silverstein, Webster & Kiemle, Spectrometric Identification of Organic Compounds 8e (data/ir_bands.csv)",
            "confidence": "medium",
            "disclaimer": "Spectre indicatif basé sur les tables de corrélation de groupes fonctionnels (non issu d'un calcul quantique DFT ; la région d'empreinte <1500 cm^-1 est schématique).",
        }

    def predict_hnmr(self, mol) -> dict:
        """Predict symmetry-grouped 1H NMR signals, integrations, multiplicities, and 400 MHz spectrum."""
        from rdkit import Chem

        mol_h = Chem.AddHs(mol)
        ranks = list(Chem.CanonicalRankAtoms(mol_h, breakTies=False))

        # Precompute rule matches on the parent heavy-atom graph (indices 0..N_heavy-1 match mol_h)
        heavy_rule: dict[int, NMRRule] = {}
        for rule in self.nmr_rules:
            if rule.pattern is None:
                continue
            for match in mol.GetSubstructMatches(rule.pattern):
                parent_idx = match[0]
                if parent_idx not in heavy_rule:
                    heavy_rule[parent_idx] = rule

        # Map each heavy atom -> list of attached H atom indices in mol_h
        heavy_to_hs: dict[int, list[int]] = {}
        for atom in mol_h.GetAtoms():
            if atom.GetAtomicNum() == 1:
                nbrs = atom.GetNeighbors()
                if nbrs:
                    heavy_to_hs.setdefault(nbrs[0].GetIdx(), []).append(atom.GetIdx())

        if not heavy_to_hs:
            return {
                "signals": [],
                "n_signals": 0,
                "total_protons": 0,
                "spectrum": [],
                "prediction": no_prediction(
                    "molecule contains no hydrogen atoms (no 1H NMR signal)",
                    "1H NMR requires at least one proton attached to the molecule.",
                ),
                "confidence": "medium",
                "source": "Silverstein 8e / Pretsch 4e (data/nmr_shifts.csv)",
            }

        # Group hydrogens by canonical symmetry rank
        rank_groups: dict[int, list[int]] = {}
        for parent_idx, h_list in heavy_to_hs.items():
            for h_idx in h_list:
                rank_groups.setdefault(ranks[h_idx], []).append(h_idx)

        signals: list[dict] = []
        for r_id, h_indices in rank_groups.items():
            rep_h = mol_h.GetAtomWithIdx(h_indices[0])
            parent = rep_h.GetNeighbors()[0]
            p_idx = parent.GetIdx()
            rule = heavy_rule.get(p_idx)

            if rule is not None:
                shift = rule.center_ppm
                group_name = rule.group_name
                exchangeable = rule.exchangeable
                shift_range = [rule.min_ppm, rule.max_ppm]
                source = rule.source
            else:
                shift = 1.30 if parent.GetAtomicNum() == 6 else 2.50
                group_name = f"Proton sur {parent.GetSymbol()}"
                exchangeable = parent.GetAtomicNum() in (7, 8, 16)
                shift_range = [round(max(0.5, shift - 0.5), 2), round(shift + 0.5, 2)]
                source = "Estimation empirique (Silverstein 8e)"

            # Shoolery additive correction for multiple halogens or oxygens on same sp3 carbon
            if parent.GetAtomicNum() == 6 and not parent.GetIsAromatic():
                n_hal = sum(1 for nb in parent.GetNeighbors() if nb.GetAtomicNum() in (9, 17, 35, 53))
                n_ox = sum(1 for nb in parent.GetNeighbors() if nb.GetAtomicNum() == 8)
                if n_hal > 1:
                    shift = round(shift + 1.65 * (n_hal - 1), 2)
                elif n_ox > 1:
                    shift = round(shift + 1.35 * (n_ox - 1), 2)

            # Vicinal 3J coupling: count non-equivalent H atoms on adjacent heavy atoms
            vicinal_by_rank: Counter[int] = Counter()
            if not exchangeable:
                for nb in parent.GetNeighbors():
                    if nb.GetAtomicNum() == 1:
                        continue
                    nb_rule = heavy_rule.get(nb.GetIdx())
                    # Exchangeable OH/NH protons typically decouple in routine CDCl3/DMSO spectra
                    if nb_rule is not None and nb_rule.exchangeable:
                        continue
                    if nb.GetAtomicNum() in (7, 8, 16):
                        continue
                    for vh_idx in heavy_to_hs.get(nb.GetIdx(), []):
                        vr = ranks[vh_idx]
                        if vr != r_id:
                            vicinal_by_rank[vr] += 1

            mult = _multiplicity_label(sorted(vicinal_by_rank.values()), exchangeable)
            signals.append({
                "shift_ppm": round(shift, 2),
                "range_ppm": shift_range,
                "integration": len(h_indices),
                "multiplicity": mult,
                "group_name": group_name,
                "exchangeable": exchangeable,
                "confidence": "medium",
                "source": source,
            })

        signals.sort(key=lambda s: s["shift_ppm"], reverse=True)
        spectrum = synthesize_nmr_spectrum(signals)
        return {
            "signals": signals,
            "n_signals": len(signals),
            "total_protons": sum(s["integration"] for s in signals),
            "frequency_MHz": 400,
            "spectrum": spectrum,
            "x_units": "ppm (δ)",
            "method": "Groupement par symétrie topologique RDKit + corrélations ¹H RMN (Silverstein 8e / Pretsch 4e) + règle (n+1) à 400 MHz",
            "source": "Silverstein 8e & Pretsch 4e (data/nmr_shifts.csv)",
            "confidence": "medium",
            "disclaimer": "Déplacements chimiques et multiplicités (n+1) estimés à partir de tables empiriques (sans effets stéréo/solvant ni couplage longue distance).",
        }

    def predict_ms(self, mol) -> dict:
        """Compute exact HRMS monoisotopic mass, isotopic envelope, DBE, Nitrogen Rule, and EI-MS fragments."""
        from rdkit import Chem
        from rdkit.Chem import Descriptors, rdMolDescriptors

        mol_h = Chem.AddHs(mol)
        counts: Counter[str] = Counter(a.GetSymbol() for a in mol_h.GetAtoms())
        formula = rdMolDescriptors.CalcMolFormula(mol)
        exact_mass = Descriptors.ExactMolWt(mol)
        avg_mass = Descriptors.MolWt(mol)

        # Double Bond Equivalents (Index of Hydrogen Deficiency): C - (H + X)/2 + N/2 + 1
        c = counts.get("C", 0)
        h = counts.get("H", 0)
        n = counts.get("N", 0)
        hal = sum(counts.get(x, 0) for x in ("F", "Cl", "Br", "I"))
        dbe = round(c - (h + hal) / 2.0 + n / 2.0 + 1.0, 1)

        nominal_mass = round(exact_mass)
        nitrogen_rule = (
            f"Masse nominale {'paire' if nominal_mass % 2 == 0 else 'impaire'} ({nominal_mass}) "
            f"↔ nombre {'pair' if n % 2 == 0 else 'impair'} d'azotes (N = {n})"
        )

        # Exact polynomial-convolution isotopic cluster
        iso_rel = _convolve_isotopes(dict(counts), max_offset=4)
        isotope_peaks = [
            {
                "label": "M⁺•" if dm == 0 else f"M+{dm}",
                "mz": round(exact_mass + dm * 1.003355, 4) if dm > 0 else round(exact_mass, 4),
                "nominal_mz": nominal_mass + dm,
                "intensity_pct": rel,
            }
            for dm, rel in iso_rel
        ]

        # Diagnostic EI-MS fragments
        fragments: list[dict] = []
        seen_mz: set[int] = set()
        for pat, kind, val, label, rel_int in self._ei_patterns:
            if pat is None or not mol.HasSubstructMatch(pat):
                continue
            mz = round(exact_mass - val, 2) if kind == "loss" else round(val, 2)
            if mz < 15.0 or mz >= exact_mass - 1.0:
                continue
            nom = round(mz)
            if nom in seen_mz:
                continue
            seen_mz.add(nom)
            fragments.append({
                "mz": mz,
                "intensity_pct": rel_int,
                "assignment": label,
            })
        fragments.sort(key=lambda f: f["mz"], reverse=True)

        # Build unified stick spectrum (fragments + molecular ion cluster)
        sticks: list[dict] = []
        for f in fragments:
            sticks.append({"mz": f["mz"], "intensity_pct": f["intensity_pct"], "label": f["assignment"], "kind": "fragment"})
        for p in isotope_peaks:
            sticks.append({"mz": round(p["mz"], 2), "intensity_pct": p["intensity_pct"], "label": p["label"], "kind": "isotope"})
        sticks.sort(key=lambda s: s["mz"])

        return {
            "formula": formula,
            "monoisotopic_mass": round(exact_mass, 4),
            "average_mass": round(avg_mass, 3),
            "dbe": dbe,
            "nitrogen_rule": nitrogen_rule,
            "adducts": {
                "[M+H]+": round(exact_mass + PROTON_MASS, 4),
                "[M+Na]+": round(exact_mass + NA_ION_MASS, 4),
                "[M-H]-": round(exact_mass - PROTON_MASS, 4),
            },
            "isotopes": isotope_peaks,
            "fragments": fragments,
            "sticks": sticks,
            "method": "Masse exacte IUPAC 2021 + convolution polynomiale isotopique exacte + clivages EI-MS diagnostiques",
            "source": "IUPAC 2021 isotopic abundances (Pure Appl. Chem.) & McLafferty, Interpretation of Mass Spectra 4e",
            "confidence": "high",
        }

    def predict_c13nmr(self, mol) -> dict:
        """Predict symmetry-grouped 13C NMR shifts + DEPT-135 phases (+1 CH/CH3, -1 CH2, 0 quat C)."""
        from rdkit import Chem

        carbons = [a for a in mol.GetAtoms() if a.GetAtomicNum() == 6]
        if not carbons:
            return {
                "signals": [],
                "n_signals": 0,
                "total_carbons": 0,
                "dept_counts": {"CH3": 0, "CH2": 0, "CH": 0, "C": 0},
                "prediction": no_prediction(
                    "molecule contains no carbon atoms (no 13C NMR signal)",
                    "13C NMR requires at least one carbon atom.",
                ),
                "confidence": "medium",
                "source": "Silverstein 8e & Pretsch 4e (data/c13_shifts.csv)",
            }

        ranks = list(Chem.CanonicalRankAtoms(mol, breakTies=False))
        carbon_rule: dict[int, C13Rule] = {}
        for rule in self.c13_rules:
            if rule.pattern is None:
                continue
            for match in mol.GetSubstructMatches(rule.pattern):
                c_idx = match[0]
                if c_idx not in carbon_rule:
                    carbon_rule[c_idx] = rule

        rank_groups: dict[int, list[int]] = {}
        for a in carbons:
            rank_groups.setdefault(ranks[a.GetIdx()], []).append(a.GetIdx())

        dept_counts = {"CH3": 0, "CH2": 0, "CH": 0, "C": 0}
        signals: list[dict] = []
        for r_id, c_indices in rank_groups.items():
            rep = mol.GetAtomWithIdx(c_indices[0])
            n_h = int(rep.GetTotalNumHs())
            c_type = {0: "C", 1: "CH", 2: "CH2", 3: "CH3"}.get(n_h, "CH3")
            dept_phase = 0 if n_h == 0 else (-1 if n_h == 2 else 1)
            dept_counts[c_type] = dept_counts.get(c_type, 0) + len(c_indices)

            rule = carbon_rule.get(rep.GetIdx())
            if rule is not None:
                shift = rule.center_ppm
                group_name = rule.group_name
                shift_range = [rule.min_ppm, rule.max_ppm]
                source = rule.source
            else:
                shift = 128.0 if rep.GetIsAromatic() else 30.0
                group_name = f"Carbone {c_type}"
                shift_range = [round(max(0.0, shift - 10.0), 1), round(shift + 10.0, 1)]
                source = "Estimation empirique (Silverstein 8e)"

            signals.append({
                "shift_ppm": round(shift, 1),
                "range_ppm": shift_range,
                "count": len(c_indices),
                "carbon_type": c_type,
                "dept135_phase": dept_phase,
                "group_name": group_name,
                "confidence": "medium",
                "source": source,
            })

        signals.sort(key=lambda s: s["shift_ppm"], reverse=True)
        return {
            "signals": signals,
            "n_signals": len(signals),
            "total_carbons": len(carbons),
            "dept_counts": dept_counts,
            "frequency_MHz": 100,
            "x_units": "ppm (δ)",
            "method": "Groupement par symétrie topologique RDKit + corrélations ¹³C RMN / DEPT-135 (Silverstein 8e / Pretsch 4e)",
            "source": "Silverstein 8e & Pretsch 4e (data/c13_shifts.csv)",
            "confidence": "medium",
            "disclaimer": "Déplacements ¹³C estimés par tables de corrélation ; les phases DEPT-135 (+1 CH/CH₃, −1 CH₂, 0 C quaternaire) sont exactes d'après la topologie moléculaire.",
        }

    def predict_all(self, mol) -> dict:
        """Return IR (also mirrored at top-level for backward compatibility), 1H NMR, 13C/DEPT-135 NMR, and MS."""
        ir = self.predict_ir(mol)
        hnmr = self.predict_hnmr(mol)
        c13nmr = self.predict_c13nmr(mol)
        ms = self.predict_ms(mol)
        out = dict(ir)
        out["ir"] = ir
        out["hnmr"] = hnmr
        out["c13nmr"] = c13nmr
        out["ms"] = ms
        return out
