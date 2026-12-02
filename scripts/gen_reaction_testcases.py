"""Generate the held-out reaction TEST set (tests/data/reactions_test.csv).

Discipline:
- Substrates here were NOT used when authoring data/reactions.csv rules
  (authoring examples: ethanol, 2-propanol, acetaldehyde, acetic acid,
  methyl acetate, benzene, ethene, acetone).
- Expected products are hand-written from the named textbook reactions, then
  canonicalised by RDKit — canonicalisation normalises identity, it does not
  predict anything.
- Every row carries dataset, record_id and source.
"""
import csv
from pathlib import Path

from rdkit import Chem

# (case_id, family, substrate, [expected product SMILES (pre-canonical)],
#  source)
CASES = [
    # oxidation
    ("oxid-butan1ol", "oxidation", "CCCCO", ["CCCC=O"],
     "textbook: Clayden 2e - primary alcohol to aldehyde (PCC)"),
    ("oxid-cyclohexanol", "oxidation", "OC1CCCCC1", ["O=C1CCCCC1"],
     "textbook: Clayden 2e - secondary alcohol to ketone (Jones/PCC)"),
    ("oxid-benzylalcohol", "oxidation", "OCc1ccccc1", ["O=Cc1ccccc1"],
     "textbook: Clayden 2e - benzylic alcohol to benzaldehyde (PCC)"),
    ("oxid-pentanal", "oxidation", "CCCCC=O", ["CCCCC(=O)O"],
     "textbook: Clayden 2e - aldehyde to carboxylic acid"),
    # esterification
    ("ester-propionic", "esterification", "CCC(=O)O", ["CCC(=O)OC"],
     "textbook: Clayden 2e - Fischer esterification"),
    ("ester-benzoic", "esterification", "OC(=O)c1ccccc1", ["COC(=O)c1ccccc1"],
     "textbook: Clayden 2e - Fischer esterification"),
    # amidation
    ("amid-butyric", "amidation", "CCCC(=O)O", ["CCCC(=O)N"],
     "textbook: Clayden 2e - amide from carboxylic acid + ammonia"),
    # acyl chloride (substitution)
    ("acylcl-benzoic", "substitution", "OC(=O)c1ccccc1", ["O=C(Cl)c1ccccc1"],
     "textbook: Clayden 2e - SOCl2 conversion to acyl chloride"),
    # salt formation
    ("salt-benzoate", "salt_formation", "OC(=O)c1ccccc1", ["O=C([O-])c1ccccc1"],
     "textbook: Clayden 2e - carboxylate salt with NaOH"),
    # saponification
    ("sapon-methylpropionate", "saponification", "COC(=O)CC", ["CCC(=O)[O-]"],
     "textbook: Clayden 2e - ester hydrolysis under base"),
    ("sapon-methylbenzoate", "saponification", "COC(=O)c1ccccc1",
     ["O=C([O-])c1ccccc1"],
     "textbook: Clayden 2e - ester hydrolysis under base"),
    # nitration of substituted aromatics (regioisomers all expected)
    ("nit-toluene", "nitration_aromatic", "Cc1ccccc1",
     ["Cc1ccccc1[N+](=O)[O-]", "Cc1cccc([N+](=O)[O-])c1",
      "Cc1ccc([N+](=O)[O-])cc1"],
     "textbook: Clayden 2e - nitration of toluene (o/m/p mixture)"),
    ("nit-chlorobenzene", "nitration_aromatic", "Clc1ccccc1",
     ["O=[N+]([O-])c1ccccc1Cl", "O=[N+]([O-])c1cccc(Cl)c1",
      "O=[N+]([O-])c1ccc(Cl)cc1"],
     "textbook: Clayden 2e - nitration of chlorobenzene (o/m/p mixture)"),
    # halogenation_aromatic
    ("chlor-benzene-test", "halogenation_aromatic", "Clc1ccccc1",
     ["Clc1ccccc1Cl", "Clc1cccc(Cl)c1", "Clc1ccc(Cl)cc1"],
     "textbook: Clayden 2e - further chlorination gives o/m/p isomers"),
    ("brom-toluene", "halogenation_aromatic", "Cc1ccccc1",
     ["Cc1ccccc1Br", "Cc1cccc(Br)c1", "Cc1ccc(Br)cc1"],
     "textbook: Clayden 2e - bromination of toluene (o/m/p mixture)"),
    # halogenation_alkene
    ("dibrom-propene", "halogenation_alkene", "CC=C", ["CC(Br)CBr"],
     "textbook: Clayden 2e - bromination of propene"),
    ("dibrom-cyclohexene", "halogenation_alkene", "C1=CCCCC1",
     ["BrC1C(Br)CCCC1"],
     "textbook: Clayden 2e - bromination of cyclohexene"),
    # hydrogenation
    ("hydrog-cyclohexene", "hydrogenation", "C1=CCCCC1", ["C1CCCCC1"],
     "textbook: Clayden 2e - catalytic hydrogenation"),
    ("hydrog-styrene", "hydrogenation", "C=Cc1ccccc1", ["CCc1ccccc1"],
     "textbook: Clayden 2e - catalytic hydrogenation"),
    ("hydrog-propene", "hydrogenation", "CC=C", ["CCC"],
     "textbook: Clayden 2e - catalytic hydrogenation"),
    # reduction
    ("red-butanone", "reduction", "CCC(C)=O", ["CCC(C)O"],
     "textbook: Clayden 2e - NaBH4 reduction of ketones"),
    ("red-benzaldehyde", "reduction", "O=Cc1ccccc1", ["OCc1ccccc1"],
     "textbook: Clayden 2e - NaBH4 reduction of aldehydes"),
    ("red-3pentanone", "reduction", "CCC(=O)CC", ["CCC(O)CC"],
     "textbook: Clayden 2e - NaBH4 reduction of ketones"),
    # dehydration
    ("dehyd-propanol", "dehydration", "CCCO", ["CC=C"],
     "textbook: Clayden 2e - acid-catalysed elimination"),
    ("dehyd-2butanol", "dehydration", "CCC(C)O", ["CCC=C", "CC=CC"],
     "textbook: Clayden 2e - butenes from 2-butanol (Zaitsev mixture)"),
    ("dehyd-1butanol", "dehydration", "CCCCO", ["CCC=C"],
     "textbook: Clayden 2e - acid-catalysed elimination"),
]

out = Path(__file__).resolve().parent.parent / "tests" / "data" / "reactions_test.csv"
out.parent.mkdir(parents=True, exist_ok=True)

rows = []
for case_id, family, substrate, expected, source in CASES:
    mol = Chem.MolFromSmiles(substrate)
    assert mol is not None, substrate
    canon_sub = Chem.MolToSmiles(mol)
    canon_exp = []
    for smi in expected:
        m = Chem.MolFromSmiles(smi)
        assert m is not None, f"{case_id}: expected {smi} does not parse"
        canon_exp.append(Chem.MolToSmiles(m))
    rows.append({
        "case_id": case_id,
        "family": family,
        "substrate_smiles": canon_sub,
        "expected_products": ";".join(sorted(canon_exp)),
        "dataset": "cf-textbook-v1",
        "record_id": f"cf-textbook-v1:{case_id}",
        "source": source,
    })

with open(out, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print(f"wrote {len(rows)} held-out test cases to {out}")
