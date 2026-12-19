"""API contract tests — ported from the legacy tests/test_api.py (Phase 1).

The success contracts of /api/props, /api/3d, /api/predict, /api/search are
unchanged from the legacy monolith; provenance fields are additive.
"""
import json


def post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json")


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.get_json()
    assert body["status"] == "ok"
    assert body["plugin_kinds"] == ["3d", "analyse", "equilibrium", "huckel",
                                    "kinetics", "lab", "mechgen", "notebook",
                                    "predict", "props", "retro", "search",
                                    "spectro", "stereo", "stoich", "thermo"]


def test_plugins_metadata(client):
    r = client.get("/api/plugins")
    plugins = r.get_json()["plugins"]
    assert len(plugins) == 16
    for p in plugins:
        for key in ("name", "kind", "description", "inputs", "outputs",
                    "confidence_rules", "cost"):
            assert key in p, f"plugin {p.get('name')} missing {key}"


def test_props_ethanol(post):
    r = post("/api/props", {"smiles": "CCO"})  # legacy flat contract still works
    assert r.status_code == 200
    body = r.get_json()
    assert body["properties"]["formula"] == "C2H6O"
    assert 45.0 < body["properties"]["mol_weight"] < 47.0
    assert body["properties"]["exact_mass"] == 46.0419


def test_props_envelope_has_provenance(post):
    r = post("/api/props", {"input": {"smiles": "CCO"}})
    env = r.get_json()["envelope"]["logp"]
    for key in ("value", "units", "method", "source", "confidence"):
        assert key in env


def test_props_aspirin(post):
    r = post("/api/props", {"smiles": "CC(=O)Oc1ccccc1C(=O)O"})
    assert r.get_json()["properties"]["formula"] == "C9H8O4"


def test_props_invalid_smiles(post):
    r = post("/api/props", {"smiles": "not-a-molecule"})
    assert r.status_code == 400
    assert "error" in r.get_json()


def test_3d_ethanol(post):
    r = post("/api/3d", {"smiles": "CCO"})
    assert r.status_code == 200
    body = r.get_json()
    assert "M  END" in body["molblock"]
    assert isinstance(body["energy_kcal_per_mol"], float)
    assert body["force_field"] == "MMFF94"


def test_3d_invalid(post):
    assert post("/api/3d", {"smiles": "X"}).status_code == 400


def test_predict_ethanol_oxidation(post):
    r = post("/api/predict", {"smiles": "CCO"})
    products = r.get_json()["reactions"]
    assert any(p["rule_id"] == "primary_alcohol_oxidation" for p in products)


def test_predict_result_shows_which_rule_fired(post):
    """Every prediction states rule, family, conditions, source, confidence."""
    r = post("/api/predict", {"smiles": "CCO"})
    for p in r.get_json()["reactions"]:
        for key in ("rule_id", "rule_name", "family", "conditions",
                    "confidence", "source", "product_smiles"):
            assert p[key], f"prediction missing {key}"


def test_predict_benzene_nitration(post):
    r = post("/api/predict", {"smiles": "c1ccccc1"})
    products = r.get_json()["reactions"]
    assert any("[N+]" in p["product_smiles"] and "[O-]" in p["product_smiles"]
               for p in products)


def test_search_acid(post):
    r = post("/api/search",
             {"smiles": "c1ccccc1", "params": {"query": "CC(=O)O"}})
    body = r.get_json()
    assert body["count"] >= 1  # aspirin contains both the benzene ring and the COOH
    for hit in body["hits"]:
        assert hit["source"]  # library rows carry a source


def test_analyse_composite(post):
    r = post("/api/analyse", {"input": {"smiles": "CC(=O)Oc1ccccc1C(=O)O"}})
    body = r.get_json()
    groups = [g["group"] for g in body["functional_groups"]]
    assert "carboxylic acid" in groups and "ester" in groups
    assert body["predicted_reactions"] >= 2
