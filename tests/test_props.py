"""Property tests checked against RDKit reference values with source columns.

Expected values live in tests/data/props_expected.csv, generated once from the
pinned RDKit version by scripts/gen_props_expected.py. Each row stores inputs,
expected outputs, dataset, record id and source, per the test data policy.
"""
import csv
from pathlib import Path

import pytest

TOL = 5e-4

CASES = list(csv.DictReader(
    open(Path(__file__).parent / "data" / "props_expected.csv", encoding="utf-8")))


@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_props_match_reference(post, case):
    r = post("/api/props", {"input": {"smiles": case["smiles"]}})
    assert r.status_code == 200
    props = r.get_json()["properties"]
    assert props["formula"] == case["formula"]
    for key in ("mol_weight", "exact_mass", "logp", "tpsa"):
        assert abs(props[key] - float(case[key])) < max(TOL, abs(float(case[key])) * 1e-6), \
            f"{case['case_id']}.{key}: {props[key]} != {case[key]}"
    for key in ("hbd", "hba", "rotatable_bonds", "formal_charge",
                "ring_count", "heavy_atom_count"):
        assert props[key] == int(case[key]), f"{case['case_id']}.{key}"


def test_reference_table_has_source_columns():
    assert CASES, "reference table must not be empty"
    for case in CASES:
        assert case["source"].strip(), f"{case['case_id']} has no source"
        assert case["dataset"].strip() and case["record_id"].strip()
