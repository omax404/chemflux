"""v1.2.0 verification suite: 13C NMR + DEPT-135, QED/Lipinski/Veber drug-likeness, and 3D Boltzmann conformers."""
from engine.spectro import SpectroEngine, load_c13_rules


def test_c13_csv_provenance_and_smarts():
    rules = load_c13_rules(compile_smarts=True)
    assert len(rules) >= 20
    for r in rules:
        assert r.source, f"missing source for {r.shift_id}"
        assert r.pattern is not None, f"invalid SMARTS for {r.shift_id}: {r.smarts}"
        assert r.min_ppm <= r.center_ppm <= r.max_ppm


def test_c13_dept135_ethanol_and_aspirin():
    from rdkit import Chem
    eng = SpectroEngine()

    # Ethanol: 2 carbons -> CH2 (phase -1, ~63 ppm) and CH3 (phase +1, ~15.5 ppm)
    eth = eng.predict_c13nmr(Chem.MolFromSmiles("CCO"))
    assert eth["total_carbons"] == 2
    assert eth["n_signals"] == 2
    by_type = {s["carbon_type"]: s for s in eth["signals"]}
    assert by_type["CH2"]["dept135_phase"] == -1
    assert by_type["CH3"]["dept135_phase"] == 1

    # Aspirin: 9 carbons, includes 2 quaternary carbonyls (phase 0, >165 ppm)
    asp = eng.predict_c13nmr(Chem.MolFromSmiles("CC(=O)Oc1ccccc1C(=O)O"))
    assert asp["total_carbons"] == 9
    quats = [s for s in asp["signals"] if s["dept135_phase"] == 0]
    assert len(quats) >= 3  # 2 carbonyls + 2 substituted aromatic ring carbons

    # Water: 0 carbons -> honest no prediction
    water = eng.predict_c13nmr(Chem.MolFromSmiles("O"))
    assert water["signals"] == []
    assert water["prediction"]["prediction"] == "no prediction"


def test_spectro_api_includes_c13nmr(client):
    r = client.post("/api/spectro", json={"input": {"smiles": "CCO"}})
    assert r.status_code == 200
    data = r.get_json()
    assert data["c13nmr"]["total_carbons"] == 2
    assert data["c13nmr"]["dept_counts"]["CH2"] == 1
    assert data["c13nmr"]["dept_counts"]["CH3"] == 1


def test_props_and_analyse_drug_likeness(client):
    r = client.post("/api/analyse", json={"input": {"smiles": "CC(=O)Oc1ccccc1C(=O)O"}})
    assert r.status_code == 200
    data = r.get_json()
    dl = data["drug_likeness"]
    assert 0.4 <= dl["qed"] <= 0.9
    assert dl["lipinski_pass"] is True
    assert dl["lipinski_violations"] == 0
    assert dl["veber_pass"] is True
    assert len(dl["radar_axes"]) == 6
    assert "fsp3" in data["properties"]
    assert "molar_refractivity" in data["properties"]


def test_3d_boltzmann_conformer_ensemble(client):
    # Pentane has multiple conformers; Boltzmann weights must sum to ~100%
    r = client.post("/api/3d", json={"input": {"smiles": "CCCCC"}, "params": {"n_conformers": 10}})
    assert r.status_code == 200
    data = r.get_json()
    confs = data["conformers"]
    assert len(confs) >= 1
    assert confs[0]["delta_e_kcal_per_mol"] == 0.0
    total_pct = sum(c["boltzmann_pct"] for c in confs)
    assert 95.0 <= total_pct <= 100.5
