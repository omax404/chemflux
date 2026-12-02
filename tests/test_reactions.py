"""Reaction engine tests: CSV loading, provenance, and the zero-core-change
"add one CSV row" guarantee."""
import csv
import shutil
from pathlib import Path

import pytest

from engine.reactions import ReactionEngine

DATA = Path(__file__).resolve().parent.parent / "data"


def test_engine_loads_all_rules():
    engine = ReactionEngine()
    assert len(engine.rules) >= 16
    assert engine.load_errors == []


def test_every_rule_row_has_source():
    with open(DATA / "reactions.csv", encoding="utf-8") as fh:
        for i, row in enumerate(csv.DictReader(fh), start=2):
            assert row["source"].strip(), f"reactions.csv row {i} has no source"
            assert row["family"].strip(), f"reactions.csv row {i} has no family"


def test_rule_examples_are_self_consistent():
    """Each rule's recorded example product must match a fresh application."""
    from rdkit import Chem
    engine = ReactionEngine()
    for rule in engine.rules:
        mol = Chem.MolFromSmiles(rule.example_smiles)
        assert mol is not None, rule.rule_id
        products = {p["product_smiles"] for p in engine.apply(mol)
                    if p["rule_id"] == rule.rule_id}
        assert rule.example_product_smiles in products, \
            f"rule {rule.rule_id}: recorded example does not reproduce"


def test_ethanol_products_carry_provenance():
    from rdkit import Chem
    engine = ReactionEngine()
    results = engine.apply(Chem.MolFromSmiles("CCO"))
    ids = {r["rule_id"] for r in results}
    assert "primary_alcohol_oxidation" in ids
    assert "alcohol_dehydration" in ids
    for r in results:
        assert r["family"] and r["conditions"] and r["source"] and r["confidence"]


def test_acetic_acid_derivatisation_family():
    from rdkit import Chem
    engine = ReactionEngine()
    by_family = {}
    for r in engine.apply(Chem.MolFromSmiles("CC(=O)O")):
        by_family.setdefault(r["family"], []).append(r["product_smiles"])
    assert "COC(C)=O" in by_family.get("esterification", [])
    assert "CC(N)=O" in by_family.get("amidation", [])
    assert "CC(=O)Cl" in by_family.get("substitution", [])
    assert "CC(=O)[O-]" in by_family.get("salt_formation", [])


def test_family_filter(post):
    r = post("/api/predict",
             {"input": {"smiles": "CCO"}, "params": {"family": "oxidation"}})
    reactions = r.get_json()["reactions"]
    assert reactions and {x["family"] for x in reactions} == {"oxidation"}


def test_no_prediction_is_honest(post):
    r = post("/api/predict", {"input": {"smiles": "C[Si](C)(C)C"}})
    body = r.get_json()
    assert body["reactions"] == []
    assert body["prediction"] == "no prediction" and body["reason"]


def test_add_one_csv_row_makes_new_rule_fire(tmp_path):
    """Adding a reaction rule = adding one CSV row; zero changes to core/."""
    tmp_csv = tmp_path / "reactions_extended.csv"
    shutil.copy(DATA / "reactions.csv", tmp_csv)
    before = ReactionEngine(tmp_csv)
    from rdkit import Chem
    assert not [r for r in before.apply(Chem.MolFromSmiles("Cc1ccccc1"))
                if r["rule_id"] == "test_aromatic_fluorination"]

    with open(tmp_csv, "a", encoding="utf-8") as fh:
        fh.write("test_aromatic_fluorination,halogenation_aromatic,"
                 "Aromatic C-H to fluoro,[cH:1]>>[c:1][F],KF 200 C,"
                 "c1ccccc1,Fc1ccccc1,medium,"
                 "test-time rule added by test_add_one_csv_row (Clayden 2e EAS chapter)\n")

    after = ReactionEngine(tmp_csv)
    results = after.apply(Chem.MolFromSmiles("Cc1ccccc1"))
    fired = [r for r in results if r["rule_id"] == "test_aromatic_fluorination"]
    assert fired, "newly added CSV row did not fire"
    assert fired[0]["source"].startswith("test-time rule")
    assert len(after.rules) == len(before.rules) + 1
