"""v0.9.0 IR Spectroscopy tests: provenance, functional-group bands, Lorentzian synthesis."""
import csv

from engine.spectro import DEFAULT_IR_CSV, synthesize_transmittance


def test_ir_bands_csv_has_sources():
    with open(DEFAULT_IR_CSV, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) >= 20
    for r in rows:
        assert r["source"].strip(), f"missing source for {r['band_id']}"
        assert int(r["min_cm1"]) <= int(r["peak_cm1"]) <= int(r["max_cm1"])


def test_transmittance_curve_bounds():
    pts = synthesize_transmittance([
        {"peak_cm1": 1715, "width_cm1": 24, "intensity": "forte"},
        {"peak_cm1": 3350, "width_cm1": 140, "intensity": "forte"},
    ])
    assert pts[0][0] == 4000.0 and pts[-1][0] == 400.0
    assert all(2.0 <= t <= 99.5 for _, t in pts)
    near_co = dict(pts)[1720.0]
    assert near_co < 25.0


def test_spectro_api_aspirin_ethanol_acetonitrile(client):
    r_asp = client.post("/api/spectro", json={"input": {"smiles": "CC(=O)Oc1ccccc1C(=O)O"}})
    assert r_asp.status_code == 200
    b_asp = r_asp.get_json()
    ids = {b["band_id"] for b in b_asp["bands"]}
    assert {"co_ester", "co_carboxylic_acid", "oh_carboxylic_acid", "cc_aromatic"} <= ids
    assert len(b_asp["spectrum"]) == 181

    r_eth = client.post("/api/spectro", json={"input": {"smiles": "CCO"}})
    assert r_eth.status_code == 200
    eth_ids = {b["band_id"] for b in r_eth.get_json()["bands"]}
    assert "oh_alcohol_free" in eth_ids and "co_ketone" not in eth_ids

    r_acn = client.post("/api/spectro", json={"input": {"smiles": "CC#N"}})
    assert r_acn.status_code == 200
    assert "cn_nitrile" in {b["band_id"] for b in r_acn.get_json()["bands"]}
