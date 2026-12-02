"""Verify every reaction rule fires on its example substrate and print products.

Run: python3 scripts/verify_rules.py
Every output here becomes the `example_product_smiles` column of
data/reactions.csv — examples are measured, not invented.
"""
from rdkit import Chem
from rdkit.Chem import AllChem

RULES = [
    ("primary_alcohol_oxidation", "oxidation",
     "[CH2:1][OX2H1:2]>>[CH1:1]=[OX1:2]", "CCO"),
    ("secondary_alcohol_oxidation", "oxidation",
     "[CH1:1][OX2H1:2]>>[CX3:1]=[OX1:2]", "CC(O)C"),
    ("aldehyde_oxidation", "oxidation",
     "[CH1:1]=[OX1:2]>>[CX3:1](=[OX1:2])[OX2H1]", "CC=O"),
    ("carboxylic_acid_esterification", "esterification",
     "[CX3:1](=[OX1:2])-[OX2H1:3]>>[CX3:1](=[OX1:2])-[OX2:3]-[CH3]", "CC(=O)O"),
    ("carboxylic_acid_amidation", "amidation",
     "[CX3:1](=[OX1:2])-[OX2H1:3]>>[CX3:1](=[OX1:2])-[NX3H2]", "CC(=O)O"),
    ("carboxylic_acid_acyl_chloride", "substitution",
     "[CX3:1](=[OX1:2])-[OX2H1:3]>>[CX3:1](=[OX1:2])-[Cl]", "CC(=O)O"),
    ("carboxylic_acid_deprotonation", "salt_formation",
     "[CX3:1](=[OX1:2])-[OX2H1:3]>>[CX3:1](=[OX1:2])-[OX1-1:3]", "CC(=O)O"),
    ("methyl_ester_saponification", "saponification",
     "[CX3:1](=[OX1:2])-[OX2:3]-[CH3:4]>>[CX3:1](=[OX1:2])-[OX1-1:3]", "COC(C)=O"),
    ("aromatic_nitration", "nitration_aromatic",
     "[cH:1]>>[c:1][N+](=O)[O-]", "c1ccccc1"),
    ("aromatic_chlorination", "halogenation_aromatic",
     "[cH:1]>>[c:1][Cl]", "c1ccccc1"),
    ("aromatic_bromination", "halogenation_aromatic",
     "[cH:1]>>[c:1][Br]", "c1ccccc1"),
    ("alkene_bromination", "halogenation_alkene",
     "[#6:1]=[#6:2]>>[#6:1]([Br])-[#6:2]([Br])", "C=C"),
    ("alkene_hydrogenation", "hydrogenation",
     "[#6:1]=[#6:2]>>[#6:1]-[#6:2]", "C=C"),
    ("ketone_reduction", "reduction",
     "[#6:1](=[OX1:2])(-[#6:3])-[#6:4]>>[#6:1]([OX2H1:2])(-[#6:3])-[#6:4]", "CC(C)=O"),
    ("aldehyde_reduction", "reduction",
     "[CH1:1]=[OX1:2]>>[CH2:1][OX2H1:2]", "CC=O"),
    ("alcohol_dehydration", "dehydration",
     "[#6:1]-[#6:2]-[OX2H1:3]>>[#6:1]=[#6:2]", "CCO"),
]

for rule_id, family, smirks, example in RULES:
    mol = Chem.MolFromSmiles(example)
    rxn = AllChem.ReactionFromSmarts(smirks)
    results = []
    seen = set()
    for products in rxn.RunReactants((mol,)):
        p = products[0]
        try:
            Chem.SanitizeMol(p)
            smi = Chem.MolToSmiles(Chem.RemoveHs(p))
            if smi not in seen:
                seen.add(smi)
                results.append(smi)
        except Exception as e:
            results.append(f"SANITIZE_FAIL({e})")
        if len(results) >= 3:
            break
    print(f"{rule_id:35s} {family:22s} {example:12s} -> {results}")
