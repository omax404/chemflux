"""Tests for exact CIP Stereochemistry (R/S, E/Z), Meso, Érythro/Thréo, and Cram/Newman/Fischer (v3.1.0)."""
from rdkit import Chem

from engine.stereo import analyze_stereochemistry


def _run(smi: str) -> dict:
    m = Chem.MolFromSmiles(smi)
    return analyze_stereochemistry(m, Chem.MolToSmiles(m, canonical=True))


def test_l_alanine_is_s_and_chiral():
    res = _run("C[C@H](N)C(=O)O")
    assert res["n_chiral_centers"] == 1
    assert res["chiral_centers"][0]["cip"] == "S"
    assert res["is_meso"] is False
    assert "Chiral" in res["optical_status"]
    assert res["unique_isomers_count"] == 2
    assert res["projections"]["mode"] == "single"
    rels = {iso["relation"] for iso in res["isomers"]}
    assert "Énantiomère" in rels


def test_meso_tartaric_acid_is_erythro_meso():
    # (2R,3S)-tartaric acid is meso & Érythro
    res = _run("O=C(O)[C@H](O)[C@H](O)C(=O)O")
    assert res["n_chiral_centers"] == 2
    assert res["is_meso"] is True
    assert "méso" in res["optical_status"].lower()
    assert res["erythro_threo"]["classification"] == "Érythro (Méso)"
    assert res["projections"]["mode"] == "pair"
    assert res["unique_isomers_count"] == 3
    assert res["max_theoretical_isomers"] == 4
    assert res["meso_isomers_count"] == 1


def test_chiral_tartaric_acid_is_threo():
    # (2R,3R)-tartaric acid is chiral & Thréo
    res = _run("O=C(O)[C@@H](O)[C@H](O)C(=O)O")
    assert res["n_chiral_centers"] == 2
    assert res["is_meso"] is False
    assert res["erythro_threo"]["classification"] == "Thréo"
    assert res["projections"]["mode"] == "pair"


def test_flat_tartaric_acid_enumerates_three_unique_one_meso():
    res = _run("O=C(O)C(O)C(O)C(=O)O")
    assert res["n_chiral_centers"] == 2
    assert res["unique_isomers_count"] == 3
    assert res["meso_isomers_count"] == 1


def test_e_2_butene_double_bond_stereo():
    res = _run("C/C=C/C")
    assert res["n_chiral_centers"] == 0
    assert res["n_stereo_double_bonds"] == 1
    assert res["double_bonds"][0]["cip"] == "E"
    assert res["unique_isomers_count"] == 2


def test_achiral_benzene():
    res = _run("c1ccccc1")
    assert res["n_chiral_centers"] == 0
    assert res["n_stereo_double_bonds"] == 0
    assert res["cip_summary"] == "Achiral"
    assert res["projections"] is None
    assert res["erythro_threo"] is None


def test_api_stereo_endpoint(post):
    r = post("/api/stereo", {"smiles": "O=C(O)[C@H](O)[C@H](O)C(=O)O"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["is_meso"] is True
    assert body["erythro_threo"]["classification"] == "Érythro (Méso)"
    assert body["projections"]["mode"] == "pair"
    assert body["isomers"][0]["drawing"]["svg"].startswith("<svg")
    assert body["source"]
