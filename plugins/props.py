"""Props plugin — refactored from the legacy /api/props endpoint.

Success contract preserved: {"smiles", "properties": {...}}. Adds "envelope"
with per-property value/units/method/source/confidence provenance.
"""
from rdkit.Chem import Descriptors, Lipinski, rdMolDescriptors

from core.plugin import Plugin  # noqa: F401  (protocol only)


class PropsPlugin:
    name = "rdkit-props"
    kind = "props"
    description = "Molecular descriptors computed locally with RDKit (no network)."
    inputs = {"input": {"smiles | molfile | inchi": "string"}}
    outputs = {
        "smiles": "canonical SMILES",
        "properties": "flat descriptor map (legacy contract)",
        "envelope": "per-property {value, units, method, source, confidence}",
    }
    confidence_rules = {
        "high": "RDKit descriptors are deterministic for a given version",
        "medium": "Crippen logP is a parametric estimate, not an experiment",
        "low": "not used",
    }
    cost = "milliseconds"

    def run(self, mol_input, params: dict) -> dict:
        mol = mol_input.mol
        props = {
            "mol_weight": round(Descriptors.MolWt(mol), 4),
            "exact_mass": round(Descriptors.ExactMolWt(mol), 4),
            "logp": round(Descriptors.MolLogP(mol), 3),
            "tpsa": round(rdMolDescriptors.CalcTPSA(mol), 3),
            "hbd": Lipinski.NumHDonors(mol),
            "hba": Lipinski.NumHAcceptors(mol),
            "rotatable_bonds": Lipinski.NumRotatableBonds(mol),
            "formal_charge": Chem_GetFormalCharge(mol),
            "formula": rdMolDescriptors.CalcMolFormula(mol),
            "ring_count": rdMolDescriptors.CalcNumRings(mol),
            "aromatic_rings": rdMolDescriptors.CalcNumAromaticRings(mol),
            "heavy_atom_count": mol.GetNumHeavyAtoms(),
        }
        envelope = {
            "mol_weight": {"units": "g/mol", "method": "RDKit MolWt (average isotopic weights)",
                            "source": "rdkit 2026.09.2", "confidence": "high"},
            "exact_mass": {"units": "g/mol", "method": "RDKit ExactMolWt (monoisotopic)",
                           "source": "rdkit 2026.09.2", "confidence": "high"},
            "logp": {"units": "dimensionless", "method": "Crippen contributions (Wildman-Crippen 1999)",
                     "source": "rdkit 2026.09.2", "confidence": "medium"},
            "tpsa": {"units": "Å^2", "method": "Ertl-Rohde-Selke topological polar surface area",
                     "source": "rdkit 2026.09.2", "confidence": "high"},
            "hbd": {"units": "count", "method": "Lipinski H donors", "source": "rdkit 2026.09.2",
                    "confidence": "high"},
            "hba": {"units": "count", "method": "Lipinski H acceptors", "source": "rdkit 2026.09.2",
                    "confidence": "high"},
            "rotatable_bonds": {"units": "count", "method": "Lipinski rotatable bonds",
                                "source": "rdkit 2026.09.2", "confidence": "high"},
            "formal_charge": {"units": "e", "method": "sum of formal atom charges",
                              "source": "rdkit 2026.09.2", "confidence": "high"},
            "formula": {"units": "string", "method": "RDKit CalcMolFormula",
                        "source": "rdkit 2026.09.2", "confidence": "high"},
            "ring_count": {"units": "count", "method": "smallest set of smallest rings",
                           "source": "rdkit 2026.09.2", "confidence": "high"},
            "aromatic_rings": {"units": "count", "method": "RDKit aromatic ring count",
                               "source": "rdkit 2026.09.2", "confidence": "high"},
            "heavy_atom_count": {"units": "count", "method": "non-hydrogen atom count",
                                 "source": "rdkit 2026.09.2", "confidence": "high"},
        }
        return {
            "smiles": mol_input.canonical_smiles,
            "properties": props,
            "envelope": {k: {"value": props[k], **v} for k, v in envelope.items()},
        }


def Chem_GetFormalCharge(mol):
    from rdkit import Chem as _Chem
    return _Chem.GetFormalCharge(mol)
