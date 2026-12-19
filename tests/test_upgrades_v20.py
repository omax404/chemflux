"""v2.0.0 verification suite: Hückel Molecular Orbital (HMO) solver & Retrosynthesis route planner."""
import math

from engine.huckel import compute_huckel
from engine.retrosynthesis import RetrosynthesisEngine, load_retro_rules


def test_huckel_benzene_exact_analytical():
    from rdkit import Chem
    res = compute_huckel(Chem.MolFromSmiles("c1ccccc1"))
    assert res["n_pi_atoms"] == 6
    assert res["n_pi_electrons"] == 6
    assert "Aromatique" in res["aromaticity"]
    assert res["is_open_shell"] is False

    # Exact Hückel eigenvalues of benzene: +2, +1, +1, -1, -1, -2
    evals = [o["energy_beta"] for o in res["orbitals"]]
    expected = [2.0, 1.0, 1.0, -1.0, -1.0, -2.0]
    for got, exp in zip(evals, expected):
        assert abs(got - exp) < 1e-3

    # Exact delocalization energy = 2.000 |beta|, HOMO-LUMO gap = 2.000 |beta|
    assert abs(res["delocalization_energy_beta"] - 2.0) < 1e-3
    assert abs(res["homo_lumo_gap_beta"] - 2.0) < 1e-3

    # Exact Coulson pi-bond order = 2/3 = 0.6667 on every C-C bond
    for b in res["bonds"]:
        assert abs(b["pi_bond_order"] - (2.0 / 3.0)) < 1e-3


def test_huckel_butadiene_and_cyclobutadiene():
    from rdkit import Chem

    # 1,3-butadiene: eigenvalues = +1.6180, +0.6180, -0.6180, -1.6180 -> gap = 1.2361
    but = compute_huckel(Chem.MolFromSmiles("C=CC=C"))
    assert but["n_pi_atoms"] == 4
    assert abs(but["homo_lumo_gap_beta"] - (2.0 * 0.618034)) < 1e-2

    # Cyclobutadiene: 4n antiaromatic open-shell diradical (two SOMOs at x=0)
    cbd = compute_huckel(Chem.MolFromSmiles("C1=CC=C1"))
    assert "Antiaromatique" in cbd["aromaticity"]
    assert cbd["is_open_shell"] is True
    assert abs(cbd["delocalization_energy_beta"]) < 1e-3

    # Ethane: no pi system -> honest no prediction
    eth = compute_huckel(Chem.MolFromSmiles("CC"))
    assert eth["prediction"]["prediction"] == "no prediction"


def test_huckel_api_pyridine(client):
    r = client.post("/api/huckel", json={"input": {"smiles": "c1ccncc1"}})
    assert r.status_code == 200
    data = r.get_json()
    assert data["n_pi_atoms"] == 6
    assert data["n_pi_electrons"] == 6
    assert data["uv_vis_lambda_max_nm"] > 150
    # Pyridine N is electronegative -> negative net pi-charge (excess pi-electron density)
    n_atom = next(a for a in data["atoms"] if a["symbol"] == "N")
    assert n_atom["net_pi_charge"] < 0


def test_retro_csv_provenance_and_smirks():
    rules = load_retro_rules(compile_rxns=True)
    assert len(rules) >= 15
    for r in rules:
        assert r.source, f"missing source for {r.rule_id}"
        assert r.rxn is not None, f"invalid SMIRKS for {r.rule_id}"


def test_retro_api_aspirin_paracetamol_biphenyl(client):
    # Aspirin -> salicylic acid + acetic anhydride
    r_asp = client.post("/api/retro", json={"input": {"smiles": "CC(=O)Oc1ccccc1C(=O)O"}})
    assert r_asp.status_code == 200
    d_asp = r_asp.get_json()
    assert d_asp["n_routes"] >= 1
    assert any(rt["rule_id"] == "retro_aryl_acetate" for rt in d_asp["routes"])

    # Paracetamol -> 4-aminophenol + acetic acid (amide coupling)
    r_par = client.post("/api/retro", json={"input": {"smiles": "CC(=O)Nc1ccc(O)cc1"}})
    assert r_par.status_code == 200
    d_par = r_par.get_json()
    assert any(rt["rule_id"] == "retro_amide" for rt in d_par["routes"])

    # Biphenyl -> Suzuki-Miyaura coupling (Ph-Br + Ph-B(OH)2)
    r_biph = client.post("/api/retro", json={"input": {"smiles": "c1ccc(-c2ccccc2)cc1"}})
    assert r_biph.status_code == 200
    d_biph = r_biph.get_json()
    assert any(rt["rule_id"] == "retro_suzuki" for rt in d_biph["routes"])

    # Methane -> honest no prediction
    r_ch4 = client.post("/api/retro", json={"input": {"smiles": "C"}})
    assert r_ch4.status_code == 200
    assert r_ch4.get_json()["prediction"]["prediction"] == "no prediction"
