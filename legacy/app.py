"""chemflux-pro — legacy monolith (pre-P1 baseline).

Original endpoints: /api/props, /api/3d, /api/predict, /api/search.
Phase 1 refactors these into plugins without changing their success contracts.
"""
from flask import Flask, jsonify, request
from rdkit import Chem
from rdkit.Chem import AllChem, Descriptors, Lipinski, rdMolDescriptors

app = Flask(__name__, static_folder="static", static_url_path="/static")

# Legacy hardcoded reaction rules (moved to data/reactions.csv in Phase 1).
RULES = [
    {
        "id": "primary_alcohol_oxidation",
        "smirks": "[CH2:1][OX2H1:2]>>[CH1:1]=[OX1:2]",
        "conditions": "PCC, CH2Cl2",
    },
    {
        "id": "carboxylic_acid_esterification",
        "smirks": "[CX3:1](=[OX1:2])-[OX2H1:3]>>[CX3:1](=[OX1:2])-[OX2:3]-[CH3]",
        "conditions": "MeOH, H2SO4 (cat.)",
    },
    {
        "id": "aromatic_nitration",
        "smirks": "[cH:1]>>[c:1][N+](=O)[O-]",
        "conditions": "HNO3 / H2SO4",
    },
]

# Legacy in-code search library (moved to data/molecules.csv in Phase 1).
LIBRARY = [
    {"name": "ethanol", "smiles": "CCO"},
    {"name": "acetic acid", "smiles": "CC(=O)O"},
    {"name": "ethyl acetate", "smiles": "CCOC(C)=O"},
    {"name": "benzene", "smiles": "c1ccccc1"},
    {"name": "toluene", "smiles": "Cc1ccccc1"},
    {"name": "phenol", "smiles": "Oc1ccccc1"},
    {"name": "aspirin", "smiles": "CC(=O)Oc1ccccc1C(=O)O"},
    {"name": "caffeine", "smiles": "Cn1cnc2c1c(=O)n(C)c(=O)n2C"},
    {"name": "glucose", "smiles": "OCC1OC(O)C(O)C(O)C1O"},
]


def parse_smiles(smiles):
    if not isinstance(smiles, str) or not smiles.strip():
        raise ValueError("SMILES string is empty")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"invalid SMILES: {smiles!r}")
    return mol


@app.errorhandler(ValueError)
def handle_value_error(e):
    return jsonify({"error": str(e)}), 400


def props_for(mol):
    return {
        "mol_weight": round(Descriptors.MolWt(mol), 4),
        "exact_mass": round(Descriptors.ExactMolWt(mol), 4),
        "logp": round(Descriptors.MolLogP(mol), 3),
        "tpsa": round(rdMolDescriptors.CalcTPSA(mol), 3),
        "hbd": Lipinski.NumHDonors(mol),
        "hba": Lipinski.NumHAcceptors(mol),
        "rotatable_bonds": Lipinski.NumRotatableBonds(mol),
        "formal_charge": Chem.GetFormalCharge(mol),
        "formula": rdMolDescriptors.CalcMolFormula(mol),
        "ring_count": rdMolDescriptors.CalcNumRings(mol),
        "heavy_atom_count": mol.GetNumHeavyAtoms(),
    }


@app.post("/api/props")
def api_props():
    mol = parse_smiles((request.get_json(force=True, silent=True) or {}).get("smiles", ""))
    return jsonify({"smiles": Chem.MolToSmiles(mol), "properties": props_for(mol)})


@app.post("/api/3d")
def api_3d():
    mol = parse_smiles((request.get_json(force=True, silent=True) or {}).get("smiles", ""))
    mol3d = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = 42
    cid = AllChem.EmbedMolecule(mol3d, params)
    if cid != 0:
        return jsonify({"error": "could not generate 3D conformer"}), 400
    AllChem.MMFFOptimizeMolecule(mol3d)
    ff = AllChem.MMFFGetMoleculeProperties(mol3d)
    energy = AllChem.MMFFGetMoleculeForceField(mol3d, ff).CalcEnergy()
    return jsonify({
        "molblock": Chem.MolToMolBlock(mol3d),
        "energy_kcal_per_mol": round(energy, 3),
        "method": "ETKDGv3 + MMFF94",
    })


@app.post("/api/predict")
def api_predict():
    mol = parse_smiles((request.get_json(force=True, silent=True) or {}).get("smiles", ""))
    reactions = []
    for rule in RULES:
        rxn = AllChem.ReactionFromSmarts(rule["smirks"])
        for products in rxn.RunReactants((mol,)):
            product = products[0]
            try:
                Chem.SanitizeMol(product)
            except Exception:
                continue
            reactions.append({
                "product_smiles": Chem.MolToSmiles(Chem.RemoveHs(product)),
                "rule_id": rule["id"],
                "conditions": rule["conditions"],
            })
            break
    return jsonify({"reactions": reactions})


@app.post("/api/search")
def api_search():
    body = request.get_json(force=True, silent=True) or {}
    mol = parse_smiles(body.get("smiles", ""))
    qmol = parse_smiles(body.get("query", ""))
    hits = []
    for entry in LIBRARY:
        lib = Chem.MolFromSmiles(entry["smiles"])
        if lib is not None and lib.HasSubstructMatch(mol) and lib.HasSubstructMatch(qmol):
            hits.append(entry)
    return jsonify({"matches": len(hits) > 0, "count": len(hits), "hits": hits})


@app.get("/api/health")
def api_health():
    return jsonify({"status": "ok", "app": "chemflux-pro", "version": "0.0.1-legacy"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001)
