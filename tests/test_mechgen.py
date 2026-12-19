"""Tests for dynamic elementary mechanism generator (v3.0.0 — 11 families + ΔG‡ profile)."""
from rdkit import Chem

from engine.mech_gen import generate_mechanism


def _gen(sub_smiles: str, reag_smiles: str) -> dict:
    m = Chem.MolFromSmiles(sub_smiles)
    can = Chem.MolToSmiles(m, canonical=True)
    return generate_mechanism(m, can, reag_smiles)


def test_sn2_bromoethane_hydroxide():
    res = _gen("CCBr", "[OH-]")
    assert res["family"] == "SN2"
    assert res["n_steps"] == 1
    assert res["steps"][0]["charge_conserved"] is True
    assert res["steps"][0]["is_rds"] is True
    assert len(res["energy_profile"]) == 3
    prod_smiles = [p["smiles"] for p in res["steps"][0]["products"]]
    assert "CCO" in prod_smiles
    assert "[Br-]" in prod_smiles


def test_sn2_amine_two_step():
    res = _gen("CBr", "N")
    assert res["family"] == "SN2"
    assert res["n_steps"] == 2
    assert all(st["charge_conserved"] for st in res["steps"])
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "CN" in final_prods


def test_sn1_tert_butyl_bromide_water():
    res = _gen("CC(C)(C)Br", "O")
    assert res["family"] == "SN1"
    assert res["n_steps"] == 3
    assert res["steps"][0]["is_rds"] is True
    assert len(res["energy_profile"]) == 7
    assert all(st["charge_conserved"] for st in res["steps"])
    step1_prods = [p["smiles"] for p in res["steps"][0]["products"]]
    assert any("[C+]" in s for s in step1_prods)
    assert "[Br-]" in step1_prods
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "CC(C)(C)O" in final_prods


def test_e2_zaitsev_and_hofmann():
    # 2-bromo-2-methylbutane + HO- -> Zaitsev (trisubstituted alkene)
    res_z = _gen("CCC(C)(C)Br", "[OH-]")
    assert res_z["family"] == "E2"
    assert res_z["n_steps"] == 1
    assert res_z["steps"][0]["charge_conserved"] is True
    assert "CC=C(C)C" in [p["smiles"] for p in res_z["steps"][0]["products"]]

    # Bulky t-BuO- -> Hofmann (less substituted terminal alkene)
    res_h = _gen("CCC(C)(C)Br", "[O-]C(C)(C)C")
    assert res_h["family"] == "E2"
    assert res_h["steps"][0]["charge_conserved"] is True
    assert "C=C(C)CC" in [p["smiles"] for p in res_h["steps"][0]["products"]]


def test_sear_nitration_wheland_complex():
    res = _gen("c1ccccc1", "O=[N+]=O")
    assert res["family"] == "SEAr"
    assert res["n_steps"] == 2
    assert res["steps"][0]["is_rds"] is True
    assert all(st["charge_conserved"] for st in res["steps"])
    # Step 1 forms Wheland arenium carbocation ([CH+] in benzene ring)
    assert any("[CH+]" in p["smiles"] or "[C+]" in p["smiles"] for p in res["steps"][0]["products"])
    # Final product is nitrobenzene (RDKit canonical SMILES: O=[N+]([O-])c1ccccc1)
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "O=[N+]([O-])c1ccccc1" in final_prods


def test_sear_bromination_benzene():
    res = _gen("c1ccccc1", "BrBr")
    assert res["family"] == "SEAr"
    assert res["n_steps"] == 2
    assert all(st["charge_conserved"] for st in res["steps"])
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "Brc1ccccc1" in final_prods


def test_hydride_reduction_nabh4():
    res = _gen("CC(=O)C", "[BH4-]")
    assert res["family"] == "Réduction hydrure"
    assert res["n_steps"] == 2
    assert all(st["charge_conserved"] for st in res["steps"])
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "CC(C)O" in final_prods


def test_aldol_acetaldehyde_hydroxide():
    res = _gen("CC=O", "[OH-]")
    assert res["family"] == "Aldol"
    assert res["n_steps"] == 3
    assert all(st["charge_conserved"] for st in res["steps"])
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "CC(O)CC=O" in final_prods


def test_snac_acyl_chloride_amine():
    res = _gen("CC(=O)Cl", "CN")
    assert res["family"] == "SNAc"
    assert res["n_steps"] == 3
    assert all(st["charge_conserved"] for st in res["steps"])
    s1 = [p["smiles"] for p in res["steps"][0]["products"]]
    assert any("[O-]" in s and "[NH2+]" in s for s in s1)
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "CNC(C)=O" in final_prods


def test_snac_ester_saponification():
    res = _gen("CC(=O)OCC", "[OH-]")
    assert res["family"] == "SNAc"
    assert res["n_steps"] == 3
    assert all(st["charge_conserved"] for st in res["steps"])
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "CCO" in final_prods
    assert "CC(=O)[O-]" in final_prods


def test_grignard_addition_acetone():
    res = _gen("CC(=O)C", "C[Mg]Br")
    assert res["family"] == "Addition nucléophile"
    assert res["n_steps"] == 2
    assert all(st["charge_conserved"] for st in res["steps"])
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "CC(C)(C)O" in final_prods


def test_markovnikov_alkene_hbr():
    res = _gen("CC=C", "Br")
    assert res["family"] == "Addition électrophile (AdE)"
    assert res["n_steps"] == 2
    assert res["steps"][0]["is_rds"] is True
    assert all(st["charge_conserved"] for st in res["steps"])
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "CC(C)Br" in final_prods


def test_epoxide_ring_opening():
    res = _gen("C1CO1", "[OH-]")
    assert res["family"] == "Ouverture d'époxyde (SN2)"
    assert res["n_steps"] == 2
    assert all(st["charge_conserved"] for st in res["steps"])
    final_prods = [p["smiles"] for p in res["steps"][-1]["products"]]
    assert "OCCO" in final_prods


def test_acid_base_transfer():
    res = _gen("CC(=O)O", "[OH-]")
    assert res["family"] == "Acide–Base"
    assert res["n_steps"] == 1
    assert res["steps"][0]["charge_conserved"] is True
    final_prods = [p["smiles"] for p in res["steps"][0]["products"]]
    assert "CC(=O)[O-]" in final_prods
    assert "O" in final_prods


def test_honest_no_prediction_unreactive():
    res = _gen("C", "O")
    assert res["steps"] == []
    assert res["prediction"]["prediction"] == "no prediction"


def test_api_mechgen_endpoint(post):
    r = post("/api/mechgen", {
        "smiles": "CC(=O)Cl",
        "params": {"reagent": "CN"},
    })
    assert r.status_code == 200
    body = r.get_json()
    assert body["family"] == "SNAc"
    assert body["n_steps"] == 3
    assert len(body["energy_profile"]) == 7
    assert body["steps"][0]["reactants"][0]["drawing"]["svg"].startswith("<svg")
    assert body["source"]


def test_api_mechgen_invalid_reagent(post):
    r = post("/api/mechgen", {
        "smiles": "CCBr",
        "params": {"reagent": "not-valid-smiles"},
    })
    assert r.status_code == 200
    body = r.get_json()
    assert body["prediction"]["prediction"] == "no prediction"
    assert body["confidence"] == "low"
