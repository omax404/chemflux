"""P2 reaction-engine metric tests.

Policy §4: per-family coverage and precision on a held-out TEST set whose
substrates were not used while authoring rules. Never a blended accuracy.
"""
import csv
from pathlib import Path

import pytest
from rdkit import Chem

from engine.metrics import evaluate_cases, load_cases, TEST_CSV, TRAIN_CSV


class FakeEngine:
    """Deterministic fake engine for metrics-math unit tests."""

    def __init__(self, behaviour):
        self.behaviour = behaviour  # smiles -> list of products

    def apply(self, mol, family=None):
        return [{"product_smiles": p, "family": family or "f1",
                 "rule_id": "fake"} for p in self.behaviour.get(
                     Chem.MolToSmiles(mol), [])]


def test_train_and_test_split_exists_and_is_documented():
    train = load_cases(TRAIN_CSV)
    test = load_cases(TEST_CSV)
    assert len(train) >= 8 and len(test) >= 25
    # the split must be a real split: no substrate shared between sets
    train_sub = {c["substrate_smiles"] for c in train}
    test_sub = {c["substrate_smiles"] for c in test}
    assert not (train_sub & test_sub), "substrates leaked between train and test"


def test_test_case_rows_have_provenance():
    for case in load_cases(TEST_CSV):
        assert case["source"].strip()
        assert case["dataset"].strip() and case["record_id"].strip()
        assert case["expected_products"], case["case_id"]


def test_metrics_math_on_synthetic_engine():
    engine = FakeEngine({
        "CCO": ["CC=O"],          # family f1: fires, correct
        "CCCCO": ["CCCCO"],       # fires but product wrong
        "O": [],                  # does not fire
    })
    cases = [
        {"case_id": "a", "family": "f1", "substrate_smiles": "CCO",
         "expected_products": ["CC=O"], "dataset": "d", "record_id": "r1",
         "source": "s"},
        {"case_id": "b", "family": "f1", "substrate_smiles": "CCCCO",
         "expected_products": ["CCCC=O"], "dataset": "d", "record_id": "r2",
         "source": "s"},
        {"case_id": "c", "family": "f1", "substrate_smiles": "O",
         "expected_products": ["O"], "dataset": "d", "record_id": "r3",
         "source": "s"},
    ]
    report = evaluate_cases(engine, cases)
    fam = report["families"]["f1"]
    assert fam["n_cases"] == 3 and fam["fired"] == 2 and fam["correct"] == 1
    assert fam["coverage"] == pytest.approx(0.667, abs=1e-9)   # 2/3 rounded
    assert fam["precision"] == pytest.approx(0.5, abs=1e-9)    # 1/2 rounded


def test_held_out_evaluation_every_family_covered(app):
    from engine.metrics import held_out_report
    engine = app.extensions["registry"].get("predict")._engine
    report = held_out_report(engine)
    assert report["families"], "no families evaluated"
    for fam, m in report["families"].items():
        assert m["n_cases"] > 0
        assert 0.0 <= m["coverage"] <= 1.0 and 0.0 <= m["precision"] <= 1.0
        assert m["coverage"] == 1.0, \
            f"family {fam} has cases that never fire: scope bug or bad test case"


def test_no_blended_accuracy_is_reported(client):
    """The report exposes per-family metrics only — the word 'accuracy' as a
    single blended score must not appear in the payload."""
    r = client.get("/api/predict/report")
    assert r.status_code == 200
    body = r.get_json()
    assert "accuracy" not in body
    assert "families" in body and body["n_cases"] >= 25
    for fam, m in body["families"].items():
        assert set(m) >= {"n_cases", "fired", "correct", "coverage", "precision"}


def test_metrics_script_runs_clean():
    import subprocess
    import sys
    root = Path(__file__).resolve().parent.parent
    out = subprocess.run(
        [sys.executable, str(root / "scripts" / "report_metrics.py")],
        capture_output=True, text=True, cwd=root, timeout=120)
    assert out.returncode == 0, out.stderr
    assert "coverage" in out.stdout and "precision" in out.stdout
