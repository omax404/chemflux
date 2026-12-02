"""Reaction rule engine: loads rules from data/reactions.csv at startup.

Adding a rule = adding one CSV row. Zero core changes required.
Every prediction result carries rule_id, family, conditions, source, confidence.
"""
import csv
import dataclasses
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import AllChem

DEFAULT_RULES_CSV = Path(__file__).resolve().parent.parent / "data" / "reactions.csv"

REQUIRED_COLUMNS = {
    "rule_id", "family", "name", "smirks", "conditions",
    "example_smiles", "example_product_smiles", "confidence", "source",
}


@dataclasses.dataclass
class Rule:
    rule_id: str
    family: str
    name: str
    smirks: str
    conditions: str
    example_smiles: str
    example_product_smiles: str
    confidence: str
    source: str
    rxn: object = None  # compiled AllChem.Reaction


class ReactionEngine:
    """Loads reaction rules from CSV and applies them to molecules."""

    def __init__(self, csv_path: Path = DEFAULT_RULES_CSV):
        self.csv_path = Path(csv_path)
        self.rules: list[Rule] = []
        self.load_errors: list[str] = []
        self.load()

    def load(self) -> None:
        rules, errors = [], []
        with open(self.csv_path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
            if missing:
                raise ValueError(
                    f"{self.csv_path} is missing required columns: {sorted(missing)}"
                )
            for i, row in enumerate(reader, start=2):
                if not (row.get("rule_id") or "").strip():
                    continue  # skip blank lines
                if not (row.get("source") or "").strip():
                    errors.append(f"row {i} ({row['rule_id']}): missing source")
                    continue
                try:
                    rxn = AllChem.ReactionFromSmarts(row["smirks"])
                    if rxn.GetNumReactantTemplates() != 1:
                        errors.append(
                            f"row {i} ({row['rule_id']}): single-reactant SMIRKS required"
                        )
                        continue
                    rules.append(Rule(
                        rule_id=row["rule_id"].strip(),
                        family=row["family"].strip(),
                        name=row["name"].strip(),
                        smirks=row["smirks"].strip(),
                        conditions=row["conditions"].strip(),
                        example_smiles=row["example_smiles"].strip(),
                        example_product_smiles=row["example_product_smiles"].strip(),
                        confidence=row["confidence"].strip() or "medium",
                        source=row["source"].strip(),
                        rxn=rxn,
                    ))
                except Exception as exc:
                    errors.append(f"row {i} ({row.get('rule_id')}): {exc}")
        self.rules = rules
        self.load_errors = errors

    def reload(self) -> None:
        self.load()

    def apply(self, mol: Chem.Mol, family: str | None = None) -> list[dict]:
        """Apply all rules; return products with full provenance, deduplicated."""
        results, seen = [], set()
        for rule in self.rules:
            if family and rule.family != family:
                continue
            for products in rule.rxn.RunReactants((mol,)):
                product = products[0]
                try:
                    Chem.SanitizeMol(product)
                    smiles = Chem.MolToSmiles(Chem.RemoveHs(product))
                except Exception:
                    continue
                key = (rule.rule_id, smiles)
                if key in seen:
                    continue
                seen.add(key)
                results.append({
                    "product_smiles": smiles,
                    "rule_id": rule.rule_id,
                    "rule_name": rule.name,
                    "family": rule.family,
                    "conditions": rule.conditions,
                    "confidence": rule.confidence,
                    "source": rule.source,
                })
        return results

    def families(self) -> list[str]:
        return sorted({r.family for r in self.rules})
