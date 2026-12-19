"""Props plugin — molecular descriptors + QED, Lipinski Ro5, Veber, and BBB drug-likeness."""
from rdkit import Chem
from rdkit.Chem import Crippen, Descriptors, Lipinski, QED, rdMolDescriptors

from core.plugin import Plugin  # noqa: F401  (protocol only)


class PropsPlugin:
    name = "rdkit-props-v2"
    kind = "props"
    description = ("Molecular descriptors, QED drug-likeness (Bickerton 2012), Lipinski Ro5, "
                   "Veber bioavailability, and BBB heuristic computed locally with RDKit.")
    inputs = {"input": {"smiles | molfile | inchi": "string"}}
    outputs = {
        "smiles": "canonical SMILES",
        "properties": "flat descriptor map (legacy contract + QED, Fsp3, MolMR, chiral centers)",
        "drug_likeness": "Lipinski Ro5, Veber, BBB heuristic, and normalized 6-axis radar data",
        "envelope": "per-property {value, units, method, source, confidence}",
    }
    confidence_rules = {
        "high": "RDKit topological/exact descriptors are deterministic for a given version",
        "medium": "Crippen logP, MolMR, and QED are parametric medicinal-chemistry models",
        "low": "not used",
    }
    cost = "milliseconds"

    def run(self, mol_input, params: dict) -> dict:
        mol = mol_input.mol
        mw = round(Descriptors.MolWt(mol), 4)
        logp = round(Descriptors.MolLogP(mol), 3)
        tpsa = round(rdMolDescriptors.CalcTPSA(mol), 3)
        hbd = Lipinski.NumHDonors(mol)
        hba = Lipinski.NumHAcceptors(mol)
        rot = Lipinski.NumRotatableBonds(mol)
        qed_val = round(float(QED.qed(mol)), 3)
        fsp3 = round(float(rdMolDescriptors.CalcFractionCSP3(mol)), 3)
        mol_mr = round(float(Crippen.MolMR(mol)), 2)
        chiral = len(Chem.FindMolChiralCenters(mol, includeUnassigned=True))

        props = {
            "mol_weight": mw,
            "exact_mass": round(Descriptors.ExactMolWt(mol), 4),
            "logp": logp,
            "tpsa": tpsa,
            "hbd": hbd,
            "hba": hba,
            "rotatable_bonds": rot,
            "formal_charge": Chem.GetFormalCharge(mol),
            "formula": rdMolDescriptors.CalcMolFormula(mol),
            "ring_count": rdMolDescriptors.CalcNumRings(mol),
            "aromatic_rings": rdMolDescriptors.CalcNumAromaticRings(mol),
            "heavy_atom_count": mol.GetNumHeavyAtoms(),
            "qed": qed_val,
            "fsp3": fsp3,
            "molar_refractivity": mol_mr,
            "chiral_centers": chiral,
        }

        lipinski_fails = []
        if mw > 500:
            lipinski_fails.append("MW > 500")
        if logp > 5:
            lipinski_fails.append("LogP > 5")
        if hbd > 5:
            lipinski_fails.append("HBD > 5")
        if hba > 10:
            lipinski_fails.append("HBA > 10")

        drug_likeness = {
            "qed": qed_val,
            "lipinski_violations": len(lipinski_fails),
            "lipinski_details": lipinski_fails,
            "lipinski_pass": len(lipinski_fails) <= 1,
            "veber_pass": tpsa <= 140.0 and rot <= 10,
            "bbb_likely": tpsa < 90.0 and mw < 450.0 and hbd <= 3,
            "radar_axes": [
                {"label": "MW", "value": mw, "limit": 500, "ratio": round(min(mw / 500.0, 1.4), 3)},
                {"label": "LogP", "value": logp, "limit": 5, "ratio": round(min(max(logp, 0.0) / 5.0, 1.4), 3)},
                {"label": "TPSA", "value": tpsa, "limit": 140, "ratio": round(min(tpsa / 140.0, 1.4), 3)},
                {"label": "HBD", "value": hbd, "limit": 5, "ratio": round(min(hbd / 5.0, 1.4), 3)},
                {"label": "HBA", "value": hba, "limit": 10, "ratio": round(min(hba / 10.0, 1.4), 3)},
                {"label": "RotB", "value": rot, "limit": 10, "ratio": round(min(rot / 10.0, 1.4), 3)},
            ],
            "source": "Lipinski (2001), Veber (2002), Bickerton et al. Nature Chem. 2012 (QED)",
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
            "qed": {"units": "0–1", "method": "Quantitative Estimate of Drug-likeness (Bickerton 2012)",
                    "source": "rdkit 2026.09.2", "confidence": "medium"},
            "fsp3": {"units": "0–1", "method": "Fraction of sp3 carbons (Lovering 2009)",
                     "source": "rdkit 2026.09.2", "confidence": "high"},
            "molar_refractivity": {"units": "cm^3/mol", "method": "Wildman-Crippen molar refractivity",
                                   "source": "rdkit 2026.09.2", "confidence": "medium"},
            "chiral_centers": {"units": "count", "method": "RDKit CIP chiral centers (incl. unassigned)",
                               "source": "rdkit 2026.09.2", "confidence": "high"},
        }
        return {
            "smiles": mol_input.canonical_smiles,
            "properties": props,
            "drug_likeness": drug_likeness,
            "envelope": {k: {"value": props[k], **v} for k, v in envelope.items()},
        }
