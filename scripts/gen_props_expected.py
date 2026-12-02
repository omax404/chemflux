"""Generate tests/data/props_expected.csv — RDKit reference values for property tests.

Values are measured from the pinned RDKit version (deterministic reference),
with per-case dataset + record_id + source columns per the test data policy.
Run from repo root: python3 scripts/gen_props_expected.py
"""
import csv
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import Descriptors, Lipinski, rdMolDescriptors

# (name, smiles, PubChem CID) — CIDs are the published identifiers for these
# well-known compounds; used as the cross-reference source column.
CASES = [
    ("water", "O", 962),
    ("ethanol", "CCO", 702),
    ("methanol", "CO", 887),
    ("benzene", "c1ccccc1", 241),
    ("toluene", "Cc1ccccc1", 1140),
    ("phenol", "Oc1ccccc1", 996),
    ("aniline", "Nc1ccccc1", 6115),
    ("benzoic_acid", "OC(=O)c1ccccc1", 243),
    ("aspirin", "CC(=O)Oc1ccccc1C(=O)O", 2244),
    ("acetaminophen", "CC(=O)Nc1ccc(O)cc1", 1983),
    ("caffeine", "Cn1cnc2c1c(=O)n(C)c(=O)n2C", 2519),
    ("acetone", "CC(C)=O", 180),
    ("acetic_acid", "CC(=O)O", 176),
    ("ethyl_acetate", "CCOC(C)=O", 8857),
    ("glucose", "OC[C@H]1O[C@H](O)[C@H](O)[C@H](O)[C@H]1O", 5793),
    ("glycine", "NCC(=O)O", 750),
    ("urea", "NC(=O)N", 1176),
    ("butane", "CCCC", 7843),
    ("cyclohexane", "C1CCCCC1", 8077),
    ("naphthalene", "c1ccc2ccccc2c1", 931),
]

out = Path(__file__).resolve().parent.parent / "tests" / "data" / "props_expected.csv"
out.parent.mkdir(parents=True, exist_ok=True)

rows = []
rdkit_version = __import__("rdkit").__version__
for name, smiles, cid in CASES:
    mol = Chem.MolFromSmiles(smiles)
    assert mol is not None, smiles
    rows.append({
        "case_id": f"props-{name}",
        "name": name,
        "smiles": smiles,
        "formula": rdMolDescriptors.CalcMolFormula(mol),
        "mol_weight": f"{Descriptors.MolWt(mol):.4f}",
        "exact_mass": f"{Descriptors.ExactMolWt(mol):.4f}",
        "logp": f"{Descriptors.MolLogP(mol):.3f}",
        "tpsa": f"{rdMolDescriptors.CalcTPSA(mol):.3f}",
        "hbd": Lipinski.NumHDonors(mol),
        "hba": Lipinski.NumHAcceptors(mol),
        "rotatable_bonds": Lipinski.NumRotatableBonds(mol),
        "formal_charge": Chem.GetFormalCharge(mol),
        "ring_count": rdMolDescriptors.CalcNumRings(mol),
        "heavy_atom_count": mol.GetNumHeavyAtoms(),
        "dataset": "cf-regression-v1",
        "record_id": f"cf-regression-v1:{name}",
        "source": f"rdkit {rdkit_version} deterministic reference (MolWt, ExactMolWt, "
                  f"MolLogP(Crippen), CalcTPSA, Lipinski, CalcMolFormula); "
                  f"identity cross-reference: PubChem CID {cid}",
    })

with open(out, "w", newline="", encoding="utf-8") as fh:
    writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

print(f"wrote {len(rows)} cases to {out}")
