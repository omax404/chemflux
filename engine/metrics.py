"""Per-family reaction-engine metrics.

Policy: report coverage (how often a rule family fires) and precision (how
often the predicted products include every expected product) per reaction
family. NEVER report a single blended "accuracy".
"""
import csv
from pathlib import Path

TEST_CSV = Path(__file__).resolve().parent.parent / "tests" / "data" / "reactions_test.csv"
TRAIN_CSV = Path(__file__).resolve().parent.parent / "tests" / "data" / "reactions_train.csv"


def load_cases(csv_path: Path) -> list[dict]:
    """Load reaction cases. Supports both the TEST schema (case_id,
    substrate_smiles, expected_products) and the TRAIN documentation schema
    (name, smiles, note) — the train set documents what rules were authored
    against and carries no expected outputs."""
    cases = []
    with open(csv_path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            case_id = (row.get("case_id") or row.get("name") or "").strip()
            if not case_id:
                continue
            substrate = (row.get("substrate_smiles") or row.get("smiles") or "").strip()
            expected = [p for p in (row.get("expected_products") or "").split(";") if p]
            cases.append({
                "case_id": case_id,
                "family": row.get("family", "").strip(),
                "substrate_smiles": substrate,
                "expected_products": expected,
                "dataset": row.get("dataset", "").strip() or "cf-textbook-v1",
                "record_id": (row.get("record_id") or "").strip()
                             or f"cf-textbook-v1:{case_id}",
                "source": row.get("source", "").strip(),
            })
    return cases


def evaluate_cases(engine, cases: list[dict]) -> dict:
    """Run every case through the engine and aggregate per family.

    fired    = at least one prediction of that family for the substrate
    correct  = every expected product appears among the family's predictions
    coverage = fired / total      (per family)
    precision= correct / fired    (per family, 0.0 when nothing fired)
    """
    per_case = []
    for case in cases:
        from rdkit import Chem
        mol = Chem.MolFromSmiles(case["substrate_smiles"])
        if mol is None:
            per_case.append({**case, "fired": False, "correct": False,
                             "predicted": [], "error": "substrate did not parse"})
            continue
        predictions = [p for p in engine.apply(mol)
                       if p["family"] == case["family"]]
        predicted = sorted({p["product_smiles"] for p in predictions})
        fired = len(predictions) > 0
        correct = fired and set(case["expected_products"]) <= set(predicted)
        per_case.append({**case, "fired": fired, "correct": correct,
                         "predicted": predicted})
    families: dict[str, dict] = {}
    for case in per_case:
        fam = families.setdefault(case["family"], {
            "n_cases": 0, "fired": 0, "correct": 0, "coverage": 0.0, "precision": 0.0,
        })
        fam["n_cases"] += 1
        fam["fired"] += int(case["fired"])
        fam["correct"] += int(case["correct"])
    for fam in families.values():
        fam["coverage"] = round(fam["fired"] / fam["n_cases"], 3) if fam["n_cases"] else 0.0
        fam["precision"] = round(fam["correct"] / fam["fired"], 3) if fam["fired"] else 0.0
    return {"families": families, "cases": per_case}


def held_out_report(engine) -> dict:
    """Evaluate on the held-out TEST set (never used while authoring rules)."""
    return evaluate_cases(engine, load_cases(TEST_CSV))


def format_report(report: dict) -> str:
    lines = [
        f"{'family':24s} {'n':>3s} {'fired':>5s} {'correct':>7s} "
        f"{'coverage':>8s} {'precision':>9s}",
        "-" * 62,
    ]
    for fam, m in sorted(report["families"].items()):
        lines.append(
            f"{fam:24s} {m['n_cases']:>3d} {m['fired']:>5d} {m['correct']:>7d} "
            f"{m['coverage']:>8.3f} {m['precision']:>9.3f}")
    lines.append("")
    lines.append("coverage = fired / n_cases; precision = correct / fired; "
                 "per family only — no blended accuracy is reported (policy §4).")
    return "\n".join(lines)
