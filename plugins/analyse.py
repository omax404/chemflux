"""Analyse plugin — composite view used by the UI 'Analyse' button.

Combines properties + functional groups + reaction-rule suggestions + 3D
readiness in one response. Built only on the other plugins; adds no new
chemistry itself.
"""
from rdkit import Chem

from engine.draw import structure

FUNCTIONAL_GROUPS = [
    # (label, SMARTS) — adapted from the RDKit functional-group cookbook patterns
    ("carboxylic acid", "[CX3](=O)[OX2H1]"),
    ("ester", "[CX3](=O)[OX2][#6]"),
    ("amide", "[NX3][CX3](=[OX1])"),
    ("aldehyde", "[CX3H1](=O)[#6]"),
    ("ketone", "[CX3](=O)([#6])[#6]"),
    ("alcohol", "[OX2H][#6X4]"),
    ("phenol", "[OX2H][c]"),
    ("ether", "[OD2;!$([O][CX3](=[OX1]))]([#6])[#6]"),
    ("amine (primary)", "[NX3;H2][#6]"),
    ("amine (secondary)", "[NX3;H1][#6][#6]"),
    ("amine (tertiary)", "[NX3;H0][#6][#6][#6]"),
    ("nitro", "[N+](=O)[O-]"),
    ("alkene", "[CX3]=[CX3]"),
    ("alkyne", "[CX2]#[CX2]"),
    ("aromatic ring", "c1ccccc1"),
    ("halide (Cl)", "[Cl][#6]"),
    ("halide (Br)", "[Br][#6]"),
    ("nitrile", "N#[CX2]"),
]


class AnalysePlugin:
    name = "composite-analyse"
    kind = "analyse"
    description = ("Composite analysis: properties, functional groups, valence "
                   "warnings, 3D readiness and how many reaction rules apply.")
    inputs = {"input": {"smiles | molfile | inchi": "string"}}
    outputs = {"smiles": "canonical SMILES", "properties": "flat descriptor map",
               "functional_groups": "[{group, count, smarts}]", "warnings": "[string]",
               "predicted_reactions": "count", "rules_detail": "predict plugin output"}
    confidence_rules = {
        "high": "direct RDKit graph analysis",
        "medium": "Crippen logP (see props plugin)",
        "low": "not used",
    }
    cost = "milliseconds"

    def __init__(self, registry, engine):
        self._registry = registry
        self._engine = engine

    def run(self, mol_input, params: dict) -> dict:
        mol = mol_input.mol
        props = self._registry.run("props", mol_input, {})
        groups = []
        for label, smarts in FUNCTIONAL_GROUPS:
            pattern = Chem.MolFromSmarts(smarts)
            if pattern is None:
                continue
            n = len(mol.GetSubstructMatches(pattern))
            if n:
                groups.append({"group": label, "count": n, "smarts": smarts})
        warnings = []
        if any(atom.GetFormalCharge() for atom in mol.GetAtoms()):
            warnings.append("molecule carries formal charges; salt/protonation state "
                            "affects most predictions")
        try:
            Chem.GetSymmSSSR(mol)
        except Exception:
            warnings.append("ring perception failed; structure may be unusual")
        predictions = self._engine.apply(mol)
        return {
            "smiles": mol_input.canonical_smiles,
            "drawing": structure(mol),
            "properties": props["properties"],
            "drug_likeness": props.get("drug_likeness"),
            "envelope": props["envelope"],
            "functional_groups": groups,
            "warnings": warnings,
            "predicted_reactions": len(predictions),
            "rules_detail": predictions,
            "3d_ready": True,
        }
