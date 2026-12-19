"""Stereochemistry & CIP (R/S, E/Z) plugin: exact chirality, meso check, and isomer enumeration."""
from engine.stereo import analyze_stereochemistry


class StereoPlugin:
    name = "cip-stereochemistry-v1"
    kind = "stereo"
    description = ("Assigns Cahn-Ingold-Prelog (R/S, E/Z) stereodescriptors, detects meso "
                   "compounds via mirror-image canonicalization, and enumerates unique "
                   "enantiomers and diastereomers with 2D structures.")
    inputs = {"input": {"smiles | molfile | inchi": "molecule"}}
    outputs = {"chiral_centers": "[{atom_idx, symbol, cip, neighbors}]",
               "double_bonds": "[{atoms, cip}]",
               "is_meso": "bool",
               "optical_status": "string",
               "isomers": "[{smiles, cip_summary, is_meso, relation, drawing}]"}
    confidence_rules = {
        "high": "exact RDKit modern CIP algorithm (IUPAC 2013) + mirror-image canonicalization",
        "medium": "atropisomers / axial chirality (allenes, biaryls) are not enumerated",
    }
    cost = "milliseconds"

    def run(self, mol_input, params: dict) -> dict:
        return analyze_stereochemistry(mol_input.mol, mol_input.canonical_smiles)
