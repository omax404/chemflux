"""Structured errors: every API failure returns {error, code, hint} and the
server keeps running."""
import json


def post_raw(client, url, raw=None, content_type=None):
    return client.post(url, data=raw, content_type=content_type)


def expect_structured(body):
    assert set(body) >= {"error", "code", "hint"}, f"not structured: {body}"
    assert body["error"] and body["code"] and body["hint"]


def test_invalid_smiles(post):
    r = post("/api/props", {"input": {"smiles": "C1CC"}})  # unclosed ring
    assert r.status_code == 400
    expect_structured(r.get_json())
    assert r.get_json()["code"] == "INVALID_SMILES"


def test_empty_smiles(post):
    r = post("/api/props", {"input": {"smiles": ""}})
    assert r.status_code == 400
    assert r.get_json()["code"] == "INVALID_INPUT"


def test_no_structure_field(post):
    r = post("/api/props", {"foo": "bar"})
    assert r.status_code == 400
    assert r.get_json()["code"] == "INVALID_INPUT"


def test_body_not_json(client):
    r = post_raw(client, "/api/props", raw="hello world",
                 content_type="text/plain")
    assert r.status_code == 400
    expect_structured(r.get_json())


def test_json_array_body(post):
    r = post("/api/props", ["CCO"])
    assert r.status_code == 400
    expect_structured(r.get_json())


def test_field_wrong_type(post):
    r = post("/api/props", {"input": {"smiles": 12345}})
    assert r.status_code == 400
    assert r.get_json()["code"] == "INVALID_INPUT"


def test_search_missing_query(post):
    r = post("/api/search", {"input": {"smiles": "CCO"}})
    assert r.status_code == 400
    assert r.get_json()["code"] == "INVALID_INPUT"


def test_search_invalid_query_smiles(post):
    r = post("/api/search", {"input": {"smiles": "CCO"},
                             "params": {"query": "((("}})
    assert r.status_code == 400
    assert r.get_json()["code"] == "INVALID_SMILES"


def test_huge_input_does_not_crash(post):
    r = post("/api/props", {"input": {"smiles": "C" * 50000}})
    assert r.status_code == 400
    expect_structured(r.get_json())


def test_unknown_endpoint(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404
    expect_structured(r.get_json())


def test_wrong_method(client):
    r = client.get("/api/props")
    assert r.status_code == 405
    expect_structured(r.get_json())


def test_server_survives_bad_requests(client, post):
    post("/api/props", {"input": {"smiles": "garbage"}})
    post("/api/3d", {"input": {42: "x"}})
    post_raw(client, "/api/predict", raw="\x00\x01binary")
    r = client.get("/api/health")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_molfile_input_roundtrip(post):
    from rdkit import Chem
    from rdkit.Chem import AllChem
    mol = Chem.AddHs(Chem.MolFromSmiles("CCO"))
    AllChem.EmbedMolecule(mol, AllChem.ETKDGv3())
    molblock = Chem.MolToMolBlock(mol)
    r = post("/api/props", {"input": {"molfile": molblock}})
    assert r.status_code == 200
    assert r.get_json()["properties"]["formula"] == "C2H6O"


def test_inchi_input_roundtrip(post):
    inchi = "InChI=1S/C2H6O/c1-2-3/h3H,2H2,1H3"
    r = post("/api/props", {"input": {"inchi": inchi}})
    assert r.status_code == 200
    assert r.get_json()["smiles"] == "CCO"
