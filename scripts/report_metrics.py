"""Print the per-family coverage/precision report on the held-out TEST set.

Run: python3 scripts/report_metrics.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.metrics import format_report, held_out_report, load_cases, TEST_CSV
from engine.reactions import ReactionEngine


def main() -> None:
    engine = ReactionEngine()
    train = load_cases(Path(__file__).resolve().parent.parent /
                       "tests" / "data" / "reactions_train.csv")
    print(f"TRAIN set: {len(train)} authoring cases "
          f"(tests/data/reactions_train.csv)")
    print(f"TEST set (held out): {TEST_CSV}")
    print()
    report = held_out_report(engine)
    print(format_report(report))
    misses = [c for c in report["cases"] if c["fired"] and not c["correct"]]
    nofire = [c for c in report["cases"] if not c["fired"]]
    if misses:
        print("\nFIRED BUT WRONG:")
        for c in misses:
            print(f"  {c['case_id']}: expected={c['expected_products']} "
                  f"predicted={c['predicted']}")
    if nofire:
        print("\nNOT FIRED:")
        for c in nofire:
            print(f"  {c['case_id']} (family {c['family']})")


if __name__ == "__main__":
    main()
