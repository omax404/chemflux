"""Predict plugin — refactored from the legacy /api/predict endpoint.

Rules now come from data/reactions.csv (loaded by engine.reactions.ReactionEngine
at startup). Every result states which rule fired, its family, conditions,
source and confidence. Success contract preserved (product_smiles, rule_id,
conditions); family/rule_name/source/confidence are additive.
"""
from core.errors import ChemFluxError
from core.result import no_prediction
from engine.draw import structure


class PredictPlugin:
    name = "rule-engine-v1"
    kind = "predict"
    description = ("Single-step reaction prediction from CSV reaction rules; "
                   "shows which rule fired in every result.")
    inputs = {"input": {"smiles | molfile | inchi": "string"},
              "params": {"family": "optional family filter"}}
    outputs = {"reactions": "[{product_smiles, rule_id, rule_name, family, conditions, "
                            "confidence, source}]",
               "no_prediction": "present when no rule fired"}
    confidence_rules = {
        "high": "rule fired and rule confidence column is high",
        "medium": "rule fired but rule scope is broad (regiochemistry/stereo not modelled)",
        "low": "not used",
    }
    cost = "milliseconds"

    def __init__(self, engine):
        self._engine = engine

    def run(self, mol_input, params: dict) -> dict:
        reactions = self._engine.apply(mol_input.mol, family=params.get("family"))
        if not reactions:
            return {
                "reactions": [],
                **no_prediction(
                    f"no reaction rule in data/reactions.csv matches "
                    f"{mol_input.canonical_smiles!r}",
                    "The rule set covers alcohols, aldehydes, ketones, carboxylic acids, "
                    "esters, alkenes and aromatic C-H transformations.",
                ),
            }
        for r in reactions:
            r["product"] = structure(r["product_smiles"])
        return {"reactions": reactions, "reactant": structure(mol_input.mol),
                "rules_loaded": len(self._engine.rules)}
