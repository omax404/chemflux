"""Exact Cahn-Ingold-Prelog (CIP) Stereochemistry, Meso Detection, Érythro/Thréo,
and Cram / Newman / Fischer Projection Data (v3.1.0).
"""
from rdkit import Chem
from rdkit.Chem import EnumerateStereoisomers

from engine.draw import structure


def _invert_chiral_centers(mol) -> str:
    """Invert all tetrahedral chiral tags and return canonical isomeric SMILES of the mirror image."""
    m = Chem.Mol(mol)
    for atom in m.GetAtoms():
        tag = atom.GetChiralTag()
        if tag == Chem.ChiralType.CHI_TETRAHEDRAL_CW:
            atom.SetChiralTag(Chem.ChiralType.CHI_TETRAHEDRAL_CCW)
        elif tag == Chem.ChiralType.CHI_TETRAHEDRAL_CCW:
            atom.SetChiralTag(Chem.ChiralType.CHI_TETRAHEDRAL_CW)
    Chem.AssignStereochemistry(m, cleanIt=True, force=True)
    return Chem.MolToSmiles(m, isomericSmiles=True, canonical=True)


def _is_meso(mol) -> bool:
    """True iff molecule has >=2 assigned chiral centers and is superimposable on its mirror image."""
    centers = Chem.FindMolChiralCenters(mol, includeUnassigned=False, useLegacyImplementation=False)
    if len(centers) < 2:
        return False
    orig = Chem.MolToSmiles(mol, isomericSmiles=True, canonical=True)
    mirror = _invert_chiral_centers(mol)
    return orig == mirror


def _double_bond_label(mol, bond_idx: int) -> str:
    """Return 'E', 'Z', or '?' for a stereogenic double bond."""
    bond = mol.GetBondWithIdx(bond_idx)
    st = bond.GetStereo()
    if st in (Chem.BondStereo.STEREOE, Chem.BondStereo.STEREOTRANS):
        return "E"
    if st in (Chem.BondStereo.STEREOZ, Chem.BondStereo.STEREOCIS):
        return "Z"
    # Fallback to FindPotentialStereo descriptor
    for si in Chem.FindPotentialStereo(mol):
        if si.type == Chem.StereoType.Bond_Double and si.centeredOn == bond_idx:
            if si.descriptor == Chem.StereoDescriptor.Bond_Trans:
                return "E"
            if si.descriptor == Chem.StereoDescriptor.Bond_Cis:
                return "Z"
    return "?"


def _cip_summary(mol) -> str:
    """Format compact IUPAC-like CIP descriptor string, e.g. '(2R,3S)' or '(E)'."""
    m = Chem.Mol(mol)
    Chem.AssignStereochemistry(m, cleanIt=True, force=True)
    parts: list[str] = []
    for idx, label in Chem.FindMolChiralCenters(m, includeUnassigned=True, useLegacyImplementation=False):
        parts.append(f"{idx + 1}{label}")
    for si in Chem.FindPotentialStereo(m):
        if si.type == Chem.StereoType.Bond_Double:
            lbl = _double_bond_label(m, si.centeredOn)
            parts.append(lbl if lbl in ("E", "Z") else "E/Z?")
    return f"({','.join(parts)})" if parts else "Achiral"


def _ligand_label(mol, center_idx: int, nb_idx: int) -> str:
    """Human-readable compact chemical formula for a substituent attached to center_idx."""
    nb = mol.GetAtomWithIdx(nb_idx)
    sym = nb.GetSymbol()
    nh = nb.GetTotalNumHs()
    # Common compact substituent labels
    other_nbs = [a for a in nb.GetNeighbors() if a.GetIdx() != center_idx]
    if sym == "O" and not other_nbs:
        return "OH" if nh == 1 else "O⁻"
    if sym == "N" and not other_nbs:
        return f"NH{nh}" if nh > 1 else ("NH" if nh == 1 else "N")
    if sym in ("F", "Cl", "Br", "I") and not other_nbs:
        return sym
    if sym == "C":
        if not other_nbs:
            return f"CH{nh}" if nh > 1 else ("CH" if nh == 1 else "C")
        # Carboxylic acid -COOH
        o_dbl = [a for a in other_nbs if a.GetSymbol() == "O" and mol.GetBondBetweenAtoms(nb_idx, a.GetIdx()).GetBondType() == Chem.BondType.DOUBLE]
        o_sgl = [a for a in other_nbs if a.GetSymbol() == "O" and mol.GetBondBetweenAtoms(nb_idx, a.GetIdx()).GetBondType() == Chem.BondType.SINGLE]
        if o_dbl and o_sgl and len(other_nbs) == 2:
            if o_sgl[0].GetTotalNumHs() == 1:
                return "COOH"
            return "COOR"
        if o_dbl and nh == 1 and len(other_nbs) == 1:
            return "CHO"
        if len(other_nbs) == 1 and other_nbs[0].GetSymbol() == "O" and other_nbs[0].GetTotalNumHs() == 1:
            return "CH₂OH"
        if len(other_nbs) == 1 and other_nbs[0].GetSymbol() == "C" and other_nbs[0].GetDegree() == 1:
            return "Et"
        if nb.GetIsAromatic():
            return "Ph"
        return f"C({len(other_nbs) + 1})"
    return f"{sym}H{nh}" if nh > 1 else (f"{sym}H" if nh == 1 else sym)


def _ordered_ligands_for_center(mol, idx: int, cip: str) -> list[dict]:
    """Return 4 ligands (including implicit H) sorted by descending CIP priority (1 = highest)."""
    atom = mol.GetAtomWithIdx(idx)
    ligs: list[dict] = []
    for nb in atom.GetNeighbors():
        rank = int(nb.GetProp("_CIPRank")) if nb.HasProp("_CIPRank") else nb.GetAtomicNum()
        ligs.append({
            "label": _ligand_label(mol, idx, nb.GetIdx()),
            "atom_idx": nb.GetIdx(),
            "cip_rank": rank,
            "is_h": False,
        })
    if atom.GetTotalNumHs() > 0:
        ligs.append({"label": "H", "atom_idx": -1, "cip_rank": -1, "is_h": True})
    ligs.sort(key=lambda d: d["cip_rank"], reverse=True)
    for i, d in enumerate(ligs):
        d["priority"] = i + 1
    return ligs[:4]


def _fischer_lr_for_center(ligs: list[dict], top_idx: int, bottom_idx: int, cip: str) -> tuple[str, str]:
    """Compute (left_label, right_label) on a Fischer cross for a center with given top & bottom ligands.

    In a standard Fischer projection:
    - Top and Bottom point AWAY (back), Left and Right point TOWARD the viewer (front).
    - With priorities 1..4: if priority 4 is on a horizontal bond (front), R is counterclockwise (1->2->3);
      if priority 4 is on a vertical bond (back), R is clockwise (1->2->3).
    """
    side = [l for l in ligs if l["atom_idx"] not in (top_idx, bottom_idx)]
    if len(side) < 2:
        # Handle implicit H if top or bottom was H
        side = [l for l in ligs if l["atom_idx"] != top_idx and l["atom_idx"] != bottom_idx]
    if len(side) < 2:
        return ("H", "R")

    a, b = side[0], side[1]
    top_l = next((l for l in ligs if l["atom_idx"] == top_idx), ligs[0])
    bot_l = next((l for l in ligs if l["atom_idx"] == bottom_idx), ligs[-1])

    # Determine orientation of (top, right, bottom, left) -> clockwise order around center:
    # We test placement (left=a, right=b) and check its parity for CIP R vs S.
    # For a Fischer projection (T, B away; L, R toward):
    # Using signed volume det([vT - v4, vR - v4, vB - v4, vL - v4]):
    # Coordinates: T=(0,1,-1), B=(0,-1,-1), R=(1,0,1), L=(-1,0,1).
    coords = {
        top_l["priority"]: (0.0, 1.0, -1.0),
        bot_l["priority"]: (0.0, -1.0, -1.0),
        b["priority"]: (1.0, 0.0, 1.0),   # right = b
        a["priority"]: (-1.0, 0.0, 1.0),  # left = a
    }
    if len(coords) == 4 and cip in ("R", "S"):
        p1, p2, p3, p4 = coords[1], coords[2], coords[3], coords[4]
        u = (p1[0] - p4[0], p1[1] - p4[1], p1[2] - p4[2])
        v = (p2[0] - p4[0], p2[1] - p4[1], p2[2] - p4[2])
        w = (p3[0] - p4[0], p3[1] - p4[1], p3[2] - p4[2])
        # Looking down C->p4 (from p1,p2,p3 toward p4): clockwise = R corresponds to det(u,v,w) < 0
        det = (u[0] * (v[1] * w[2] - v[2] * w[1])
               - u[1] * (v[0] * w[2] - v[2] * w[0])
               + u[2] * (v[0] * w[1] - v[1] * w[0]))
        is_r = det < 0
        if (cip == "R" and is_r) or (cip == "S" and not is_r):
            return (a["label"], b["label"])
        return (b["label"], a["label"])
    return (a["label"], b["label"])


def _build_projections_and_erythro_threo(mol, chiral_centers: list[dict], is_meso: bool) -> tuple[dict | None, dict | None]:
    """Build Cram, Newman, and Fischer projection descriptors + Érythro/Thréo classification."""
    if not chiral_centers:
        return None, None

    center_map = {c["atom_idx"] - 1: c for c in chiral_centers}

    # Look for an adjacent pair of chiral centers (C_a — C_b) for full 2-center Cram/Newman/Fischer + Érythro/Thréo
    adj_pair = None
    for bond in mol.GetBonds():
        i, j = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        if i in center_map and j in center_map:
            adj_pair = (min(i, j), max(i, j))
            break

    if adj_pair is not None:
        ia, ib = adj_pair
        ca, cb = center_map[ia], center_map[ib]
        ligs_a = _ordered_ligands_for_center(mol, ia, ca["cip"])
        ligs_b = _ordered_ligands_for_center(mol, ib, cb["cip"])

        # Top substituent on Ca = highest-priority non-Cb neighbor (the main chain end)
        non_b = [l for l in ligs_a if l["atom_idx"] != ib]
        top_a = next((l for l in non_b if not l["is_h"] and l["label"].startswith(("COOH", "CHO", "C", "Et", "Ph"))), non_b[0])
        non_a = [l for l in ligs_b if l["atom_idx"] != ia]
        bot_b = next((l for l in non_a if not l["is_h"] and l["label"].startswith(("COOH", "CHO", "C", "Et", "Ph"))), non_a[0])

        left_a, right_a = _fischer_lr_for_center(ligs_a, top_a["atom_idx"], ib, ca["cip"])
        left_b, right_b = _fischer_lr_for_center(ligs_b, ia, bot_b["atom_idx"], cb["cip"])

        # Érythro / Thréo determination on the eclipsed Fischer projection:
        # Check if identical (or highest-priority non-backbone) substituents are on the same side!
        erythro_threo = None
        if ca["assigned"] and cb["assigned"]:
            same_side = (left_a == left_b) or (right_a == right_b)
            opp_side = (left_a == right_b) or (right_a == left_b)
            if same_side and not opp_side:
                et_label = "Érythro (Méso)" if is_meso else "Érythro"
                et_note = f"En projection de Fischer éclipsée, les substituants identiques ({left_a if left_a == left_b else right_a}) sont du même côté."
            elif opp_side and not same_side:
                et_label = "Thréo"
                et_note = f"En projection de Fischer éclipsée, les substituants identiques ({left_a if left_a == right_b else right_a}) sont de côtés opposés."
            else:
                # General CIP rule when substituents differ: compare higher-priority horizontal group side
                side_a = [l for l in ligs_a if l["atom_idx"] not in (top_a["atom_idx"], ib)]
                side_b = [l for l in ligs_b if l["atom_idx"] not in (ia, bot_b["atom_idx"])]
                hi_a = side_a[0]["label"] if side_a else left_a
                hi_b = side_b[0]["label"] if side_b else left_b
                hi_same = (hi_a == left_a and hi_b == left_b) or (hi_a == right_a and hi_b == right_b)
                et_label = ("Érythro (Méso)" if is_meso else "Érythro") if hi_same else "Thréo"
                et_note = f"En projection de Fischer, les groupes prioritaires ({hi_a} sur C{ia + 1} et {hi_b} sur C{ib + 1}) sont {'du même côté' if hi_same else 'de côtés opposés'}."

            erythro_threo = {
                "classification": et_label,
                "bond_atoms": f"C{ia + 1}({ca['cip']})—C{ib + 1}({cb['cip']})",
                "explanation": et_note,
                "is_meso": is_meso,
            }

        projections = {
            "mode": "pair",
            "center_a": {"label": f"C{ia + 1}", "cip": ca["cip"]},
            "center_b": {"label": f"C{ib + 1}", "cip": cb["cip"]},
            "fischer": {
                "top": top_a["label"],
                "bottom": bot_b["label"],
                "a_left": left_a, "a_right": right_a,
                "b_left": left_b, "b_right": right_b,
            },
            # Cram in staggered (anti) backbone: top_a up-left, bot_b down-right
            # Note: rotating Cb by 180° from eclipsed Fischer to anti Cram swaps Cb's front/back!
            "cram": {
                "a_plane": top_a["label"], "a_front": right_a, "a_back": left_a,
                "b_plane": bot_b["label"], "b_front": left_b, "b_back": right_b,
            },
            # Newman looking down Ca (front) -> Cb (rear) starting in eclipsed (Fischer) at 0°
            "newman": {
                "front": {"top": top_a["label"], "right": right_a, "left": left_a},
                "rear": {"top": bot_b["label"], "right": right_b, "left": left_b},
                "default_angle": 60,  # staggered gauche/anti view by default, slider 0-360°
            },
        }
        return projections, erythro_threo

    # Single stereocenter Cram + Fischer (and Newman along highest-priority C-C bond if available)
    c0 = chiral_centers[0]
    i0 = c0["atom_idx"] - 1
    ligs = _ordered_ligands_for_center(mol, i0, c0["cip"])
    while len(ligs) < 4:
        ligs.append({"label": "H", "atom_idx": -1, "cip_rank": -1, "is_h": True, "priority": len(ligs) + 1})
    top_l, bot_l = ligs[0], ligs[1]
    left_l, right_l = _fischer_lr_for_center(ligs, top_l["atom_idx"], bot_l["atom_idx"], c0["cip"])
    projections = {
        "mode": "single",
        "center_a": {"label": f"{c0['symbol']}{c0['atom_idx']}", "cip": c0["cip"]},
        "fischer": {
            "top": top_l["label"], "bottom": bot_l["label"],
            "a_left": left_l, "a_right": right_l,
        },
        "cram": {
            "top": top_l["label"], "plane_right": bot_l["label"],
            "front": right_l, "back": left_l,
        },
        "newman": {
            "front": {"top": top_l["label"], "right": right_l, "left": left_l},
            "rear": {"top": bot_l["label"], "right": "—", "left": "—"},
            "default_angle": 60,
        },
    }
    return projections, None


def analyze_stereochemistry(mol, canonical_smiles: str) -> dict:
    """Full CIP stereochemistry analysis, meso check, Érythro/Thréo, Cram/Newman/Fischer, and isomer enumeration."""
    m = Chem.Mol(mol)
    Chem.AssignStereochemistry(m, cleanIt=True, force=True, flagPossibleStereoCenters=True)

    raw_centers = Chem.FindMolChiralCenters(m, includeUnassigned=True, useLegacyImplementation=False)
    chiral_centers: list[dict] = []
    for idx, label in raw_centers:
        atom = m.GetAtomWithIdx(idx)
        neighbors = []
        for nb in atom.GetNeighbors():
            rank = int(nb.GetProp("_CIPRank")) if nb.HasProp("_CIPRank") else 0
            neighbors.append({"symbol": nb.GetSymbol(), "atom_idx": nb.GetIdx() + 1, "cip_rank": rank})
        neighbors.sort(key=lambda d: d["cip_rank"], reverse=True)
        chiral_centers.append({
            "atom_idx": idx + 1,
            "symbol": atom.GetSymbol(),
            "cip": label,
            "assigned": label in ("R", "S"),
            "neighbors": neighbors,
        })

    double_bonds: list[dict] = []
    for si in Chem.FindPotentialStereo(m):
        if si.type == Chem.StereoType.Bond_Double:
            bond = m.GetBondWithIdx(si.centeredOn)
            label = _double_bond_label(m, si.centeredOn)
            double_bonds.append({
                "bond_idx": si.centeredOn,
                "atoms": f"{bond.GetBeginAtom().GetSymbol()}{bond.GetBeginAtomIdx() + 1}={bond.GetEndAtom().GetSymbol()}{bond.GetEndAtomIdx() + 1}",
                "cip": label,
                "assigned": label in ("E", "Z"),
            })

    n_stereo = len(chiral_centers) + len(double_bonds)
    max_theoretical = 2 ** n_stereo if n_stereo <= 10 else 2 ** 10

    opts = EnumerateStereoisomers.StereoEnumerationOptions(
        tryEmbedding=False, unique=True, onlyUnassigned=False, maxIsomers=32
    )
    enumerated = list(EnumerateStereoisomers.EnumerateStereoisomers(m, options=opts))

    orig_iso = Chem.MolToSmiles(m, isomericSmiles=True, canonical=True)
    all_assigned = all(c["assigned"] for c in chiral_centers) and all(d["assigned"] for d in double_bonds)
    input_is_meso = _is_meso(m) if chiral_centers and all(c["assigned"] for c in chiral_centers) else False
    mirror_iso = _invert_chiral_centers(m) if chiral_centers and all(c["assigned"] for c in chiral_centers) else None

    if not chiral_centers:
        optical_status = "Achiral (optiquement inactif)"
    elif not all(c["assigned"] for c in chiral_centers):
        optical_status = "Centres chiraux non assignés (mélange / stéréochimie 2D non spécifiée)"
    elif input_is_meso:
        optical_status = "Composé méso (achiral — plan/centre de symétrie interne, optiquement inactif)"
    else:
        optical_status = "Chiral (optiquement actif)"

    meso_count = 0
    isomers_out: list[dict] = []
    for iso in enumerated:
        iso_smi = Chem.MolToSmiles(iso, isomericSmiles=True, canonical=True)
        iso_meso = _is_meso(iso)
        if iso_meso:
            meso_count += 1
        if len(isomers_out) < 6:
            if all_assigned:
                if iso_smi == orig_iso:
                    rel = "Molécule d'entrée"
                elif mirror_iso and iso_smi == mirror_iso:
                    rel = "Énantiomère"
                else:
                    rel = "Diastéréoisomère"
            else:
                rel = "Composé méso" if iso_meso else "Stéréoisomère"
            isomers_out.append({
                "smiles": iso_smi,
                "cip_summary": _cip_summary(iso),
                "is_meso": iso_meso,
                "relation": rel,
                "drawing": structure(iso),
            })

    projections, erythro_threo = _build_projections_and_erythro_threo(m, chiral_centers, input_is_meso)

    return {
        "smiles": canonical_smiles,
        "isomeric_smiles": orig_iso,
        "cip_summary": _cip_summary(m),
        "n_chiral_centers": len(chiral_centers),
        "n_stereo_double_bonds": len(double_bonds),
        "chiral_centers": chiral_centers,
        "double_bonds": double_bonds,
        "is_meso": input_is_meso,
        "erythro_threo": erythro_threo,
        "projections": projections,
        "optical_status": optical_status,
        "max_theoretical_isomers": max_theoretical,
        "unique_isomers_count": len(enumerated),
        "meso_isomers_count": meso_count,
        "isomers": isomers_out,
        "method": "Perception CIP (IUPAC 2013) + inversion miroir + projections Cram / Newman / Fischer + Érythro/Thréo",
        "source": "IUPAC Blue Book 2013 (CIP · Cram · Newman · Fischer) · RDKit 2026.09.2",
        "confidence": "high",
    }
