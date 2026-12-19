"""Retrosynthesis plugin: recursive SMIRKS disconnection route planner."""
from engine.retrosynthesis import RetrosynthesisEngine


class RetrosynthesisPlugin:
    name = "retrosynthesis-v1"
    kind = "retro"
    description = ("Recursive multi-step retrosynthesis planner using sourced textbook "
                   "disconnections (Clayden 2e / Carey & Sundberg 5e), scored by atom "
                   "economy, BertzCT complexity reduction, and building-block reachability.")
    inputs = {"input": {"smiles | molfile | inchi": "string"},
              "params": {"max_depth": "int (1 or 2, default 2)", "max_routes": "int (default 6)"}}
    outputs = {"routes": "[{name, reagents, conditions, atom_economy_pct, precursors}]"}
    confidence_rules = {
        "high": "classic high-yielding textbook disconnections (amide, ester, Suzuki, Grignard, Williamson)",
        "medium": "regioselectivity or protecting-group compatibility must be verified",
        "low": "not used",
    }
    cost = "milliseconds"

    def __init__(self, engine: RetrosynthesisEngine | None = None):
        self._engine = engine or RetrosynthesisEngine()

    def run(self, mol_input, params: dict) -> dict:
        max_depth = max(1, min(2, int((params or {}).get("max_depth", 2))))
        max_routes = max(1, min(10, int((params or {}).get("max_routes", 6))))
        return self._engine.plan(mol_input.mol, mol_input.canonical_smiles,
                                 max_depth=max_depth, max_routes=max_routes)
