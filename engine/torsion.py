"""Torsion (dihedral) scan: relaxed MMFF scan for 3D animation.

Chemistry reference for tests: butane anti (180 deg) is the global minimum;
the gauche (60 deg) conformer is ~0.9 kcal/mol higher (textbook conformational
analysis, e.g. Clayden 2e; McMurry 9e). MMFF94 reproduces the ordering.
"""
import math

from rdkit import Chem
from rdkit.Chem import AllChem, rdMolTransforms

from core.errors import ChemFluxError


def default_scan_dihedral(mol: Chem.Mol) -> tuple[int, int, int, int]:
    """Pick the first rotatable bond with a usable reference atom on each side.

    Preference: heavy-atom references (C-C-C-O style). If neither side offers
    a heavy atom (terminal groups like -CH3), fall back to any neighbour,
    including explicit hydrogens (H-C-C-O for ethanol).
    """
    for allow_h in (False, True):
        for bond in mol.GetBonds():
            a, b = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
            if bond.GetBondTypeAsDouble() != 1.0:
                continue
            if mol.GetAtomWithIdx(a).GetAtomicNum() == 1 or \
               mol.GetAtomWithIdx(b).GetAtomicNum() == 1:
                continue
            if bond.IsInRing():
                continue
            def ref(atom_idx: int, other: int):
                for n in mol.GetAtomWithIdx(atom_idx).GetNeighbors():
                    if n.GetIdx() != other and (allow_h or
                                                n.GetAtomicNum() != 1):
                        return n.GetIdx()
                return None
            ia = ref(a, b)
            ib = ref(b, a)
            if ia is not None and ib is not None:
                return (ia, a, b, ib)
    raise ChemFluxError(
        "no rotatable bond found for the torsion scan", "NO_PREDICTION",
        "Rigid molecules (single rings, small species) have no scannable "
        "dihedral. Provide one explicitly with params.dihedral.",
    )


def torsion_scan(mol: Chem.Mol, dihedral: tuple[int, int, int, int] | None,
                 steps: int = 36, start_deg: float = 0.0) -> dict:
    """Relaxed scan: set the dihedral, constrain it, minimise the rest (MMFF)."""
    work = Chem.AddHs(mol)  # explicit Hs appended after the original atoms
    if dihedral is None:
        dihedral = default_scan_dihedral(work)
    for idx in dihedral:
        if idx >= work.GetNumAtoms():
            raise ChemFluxError(
                f"dihedral atom index {idx} out of range "
                f"(molecule has {work.GetNumAtoms()} atoms incl. hydrogens)",
                "INVALID_INPUT",
                "Indices refer to the canonical SMILES atom order (0-based); "
                "hydrogens are appended after the heavy atoms.",
            )
    eparams = AllChem.ETKDGv3()
    eparams.randomSeed = 42
    if AllChem.EmbedMolecule(work, eparams) != 0:
        raise ChemFluxError("could not embed a 3D conformer", "NO_CONFORMER",
                            "The molecule cannot be embedded by ETKDGv3.",
                            status=422)
    mmff_props = AllChem.MMFFGetMoleculeProperties(work)
    if mmff_props is None:
        raise ChemFluxError(
            "MMFF94 has no parameters for this molecule", "NO_PREDICTION",
            "Torsion scans need an MMFF94-parameterised molecule "
            "(organic CHONX).", status=422,
        )
    rdMolTransforms.SetDihedralDeg(work.GetConformer(), *dihedral,
                                   start_deg)
    frames = []
    for i in range(steps):
        angle = start_deg + i * (360.0 / steps)
        rdMolTransforms.SetDihedralDeg(work.GetConformer(), *dihedral,
                                       angle)
        ff = AllChem.MMFFGetMoleculeForceField(work, mmff_props)
        ff.MMFFAddTorsionConstraint(*dihedral, False, angle, angle, 5.0)
        ff.Minimize(maxIts=400)
        energy = float(ff.CalcEnergy())
        frames.append({
            "step": i,
            "dihedral_deg": round(angle, 1),
            "energy_kcal_per_mol": round(energy, 3),
            "molblock": Chem.MolToMolBlock(work),
        })
    e_min = min(f["energy_kcal_per_mol"] for f in frames)
    for f in frames:
        f["energy_relative_kcal_per_mol"] = round(
            f["energy_kcal_per_mol"] - e_min, 3)
    return {
        "dihedral_atoms": list(dihedral),
        "steps": steps,
        "frames": frames,
        "minimum_deg": min(frames, key=lambda f: f["energy_kcal_per_mol"])[
            "dihedral_deg"],
        "method": "relaxed MMFF94 torsion scan (dihedral constrained, "
                  "rest minimised), ETKDGv3 start geometry, seed 42",
        "force_field": "MMFF94",
        "envelope": {
            "units": "kcal/mol", "method": "relaxed MMFF94 torsion scan",
            "source": "rdkit 2026.09.2 MMFF94 (Halgren 1996 parameters)",
            "confidence": "high",
        },
    }

