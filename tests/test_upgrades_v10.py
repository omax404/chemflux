"""v1.0.0 verification suite: 1H NMR, HRMS/EI-MS, and exact charge-balance titration curves."""
import math
import pytest

from engine.equilibrium import titration_curve
from engine.spectro import SpectroEngine, load_nmr_rules


def test_nmr_csv_provenance_and_smarts():
    rules = load_nmr_rules(compile_smarts=True)
    assert len(rules) >= 20
    for r in rules:
        assert r.source, f"missing source for {r.shift_id}"
        assert r.pattern is not None, f"invalid SMARTS for {r.shift_id}: {r.smarts}"
        assert r.min_ppm <= r.center_ppm <= r.max_ppm


def test_hnmr_ethanol_symmetry_and_splitting():
    from rdkit import Chem
    eng = SpectroEngine()
    res = eng.predict_hnmr(Chem.MolFromSmiles("CCO"))
    assert res["total_protons"] == 6
    assert res["n_signals"] == 3
    by_int = {s["integration"]: s for s in res["signals"]}
    assert by_int[3]["multiplicity"] == "t"
    assert by_int[2]["multiplicity"] == "q"
    assert by_int[1]["multiplicity"] == "br s"
    assert len(res["spectrum"]) > 400


def test_hnmr_no_protons_honest_no_prediction():
    from rdkit import Chem
    eng = SpectroEngine()
    res = eng.predict_hnmr(Chem.MolFromSmiles("ClC(Cl)(Cl)Cl"))
    assert res["signals"] == []
    assert res["prediction"]["prediction"] == "no prediction"


def test_hnmr_chloroform_shoolery_deshielding():
    from rdkit import Chem
    eng = SpectroEngine()
    res = eng.predict_hnmr(Chem.MolFromSmiles("ClC(Cl)Cl"))
    assert res["n_signals"] == 1
    assert res["signals"][0]["multiplicity"] == "s"
    assert res["signals"][0]["shift_ppm"] > 6.5


def test_ms_halogen_isotope_ratios_exact():
    from rdkit import Chem
    eng = SpectroEngine()

    # Chlorobenzene: 35Cl / 37Cl -> M+2 ~ 32% of M
    cl = eng.predict_ms(Chem.MolFromSmiles("Clc1ccccc1"))
    cl_iso = {p["label"]: p["intensity_pct"] for p in cl["isotopes"]}
    assert 30.0 <= cl_iso["M+2"] <= 34.5

    # Bromobenzene: 79Br / 81Br -> M+2 ~ 97.3% of M
    br = eng.predict_ms(Chem.MolFromSmiles("Brc1ccccc1"))
    br_iso = {p["label"]: p["intensity_pct"] for p in br["isotopes"]}
    assert 95.0 <= br_iso["M+2"] <= 99.5


def test_spectro_api_multimodal_aspirin(client):
    r = client.post("/api/spectro", json={"input": {"smiles": "CC(=O)Oc1ccccc1C(=O)O"}})
    assert r.status_code == 200
    data = r.get_json()
    # Backward-compatible IR fields
    assert data["n_bands"] >= 4
    assert len(data["spectrum"]) > 100
    # 1H NMR fields
    assert data["hnmr"]["total_protons"] == 8
    assert any(s["shift_ppm"] > 10.5 for s in data["hnmr"]["signals"])
    # MS fields
    assert abs(data["ms"]["monoisotopic_mass"] - 180.0423) < 0.001
    assert data["ms"]["dbe"] == 6.0
    assert any(abs(f["mz"] - 138.03) < 0.1 for f in data["ms"]["fragments"])


def test_titration_strong_acid_exact_equivalence():
    res = titration_curve(0.1, 25.0, 0.1, pkas=None)
    assert res["acid_type"] == "acide fort"
    assert abs(res["initial_ph"] - 1.0) < 0.01
    eq = res["equivalence_points"][0]
    assert abs(eq["volume_mL"] - 25.0) < 1e-6
    assert abs(eq["ph"] - 7.0) < 0.005
    ind_names = [i["indicator"] for i in eq["indicators"]]
    assert "Bromothymol blue" in ind_names


def test_titration_weak_acid_acetic_and_indicator():
    res = titration_curve(0.1, 25.0, 0.1, pkas=[4.74])
    eq = res["equivalence_points"][0]
    assert abs(eq["volume_mL"] - 25.0) < 1e-6
    # 0.05 M acetate ion: pH = 7 + 0.5*(4.74 + log10(0.05)) = 8.72
    assert abs(eq["ph"] - 8.72) < 0.05
    ind_names = [i["indicator"] for i in eq["indicators"]]
    assert "Phenolphthalein" in ind_names
    half = res["half_equivalence_points"][0]
    assert abs(half["volume_mL"] - 12.5) < 1e-6
    assert abs(half["ph"] - 4.74) < 0.02


def test_titration_triprotic_h3po4_api(client):
    r = client.post("/api/equilibrium", json={
        "params": {
            "mode": "titration",
            "conc_acid": 0.1,
            "vol_acid_mL": 25.0,
            "conc_titrant": 0.1,
            "pkas": [2.12, 7.21, 12.32],
        }
    })
    assert r.status_code == 200
    data = r.get_json()
    eqs = data["equivalence_points"]
    assert len(eqs) == 3
    assert abs(eqs[0]["volume_mL"] - 25.0) < 1e-6
    assert abs(eqs[1]["volume_mL"] - 50.0) < 1e-6
    assert abs(eqs[2]["volume_mL"] - 75.0) < 1e-6
    assert 4.4 <= eqs[0]["ph"] <= 4.9
    assert 9.3 <= eqs[1]["ph"] <= 10.1
    assert len(data["derivative_curve"]) > 50
    assert len(data["all_indicators"]) >= 4


def test_titration_weak_and_strong_base_by_hcl(client):
    # 0.1 M NH3 (pKa of NH4+ = 9.25), 25 mL + 0.1 M HCl
    r = client.post("/api/equilibrium", json={
        "params": {
            "mode": "titration",
            "analyte_type": "base",
            "conc_acid": 0.1,
            "vol_acid_mL": 25.0,
            "conc_titrant": 0.1,
            "pkas": [9.25],
        }
    })
    assert r.status_code == 200
    data = r.get_json()
    assert data["analyte_type"] == "base"
    assert abs(data["initial_ph"] - 11.12) < 0.05
    eq = data["equivalence_points"][0]
    assert abs(eq["volume_mL"] - 25.0) < 1e-6
    # 0.05 M NH4+ -> pH = 0.5*(9.25 - log10(0.05)) = 5.275
    assert abs(eq["ph"] - 5.275) < 0.05
    assert abs(data["half_equivalence_points"][0]["ph"] - 9.25) < 0.03

    # Strong base NaOH + HCl -> pH_eq = 7.000
    sb = titration_curve(0.1, 25.0, 0.1, pkas=None, analyte_type="base")
    assert abs(sb["initial_ph"] - 13.0) < 0.01
    assert abs(sb["equivalence_points"][0]["ph"] - 7.0) < 0.005

