"""Multi-step Retrosynthesis & Disconnection Planner (offline, RDKit SMIRKS).

Applies sourced textbook retrosynthetic disconnections from data/retro_transforms.csv
(Clayden 2e / Carey & Sundberg 5e), scores routes by Atom Economy (%), BertzCT
topological complexity reduction, and commercial building-block reachability, and
recursively expands complex precursors up to depth 2.
"""
import csv
import dataclasses
from pathlib import Path

from core.result import no_prediction
from engine.draw import structure

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_RETRO_CSV = DATA_DIR / "retro_transforms.csv"
DEFAULT_MOLECULES_CSV = DATA_DIR / "molecules.csv"


@dataclasses.dataclass
class RetroRule:
    rule_id: str
    name: str
    smirks: str
    reagents: str
    conditions: str
    confidence: str
    source: str
    rxn: object = None


def load_retro_rules(csv_path: Path = DEFAULT_RETRO_CSV, compile_rxns: bool = True) -> list[RetroRule]:
    """Load retrosynthetic disconnection transforms from CSV."""
    rdChemReactions = None
    if compile_rxns:
        from rdkit.Chem import rdChemReactions as _rxn
        rdChemReactions = _rxn
    rules: list[RetroRule] = []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not (row.get("rule_id") or "").strip():
                continue
            smirks = row["smirks"].strip()
            rxn = rdChemReactions.ReactionFromSmarts(smirks) if rdChemReactions is not None else None
            rules.append(RetroRule(
                rule_id=row["rule_id"].strip(),
                name=row["name"].strip(),
                smirks=smirks,
                reagents=row["reagents"].strip(),
                conditions=row["conditions"].strip(),
                confidence=row["confidence"].strip() or "medium",
                source=row["source"].strip(),
                rxn=rxn,
            ))
    return rules


def _load_building_blocks(csv_path: Path = DEFAULT_MOLECULES_CSV) -> set[str]:
    """Canonical SMILES of built-in reference/commercial molecules."""
    from rdkit import Chem
    bbs: set[str] = set()
    if not csv_path.exists():
        return bbs
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            smi = (row.get("smiles") or "").strip()
            if not smi:
                continue
            m = Chem.MolFromSmiles(smi)
            if m is not None:
                bbs.add(Chem.MolToSmiles(m, canonical=True))
    return bbs


class RetrosynthesisEngine:
    def __init__(self, csv_path: Path = DEFAULT_RETRO_CSV):
        self.csv_path = Path(csv_path)
        self.rules = load_retro_rules(self.csv_path, compile_rxns=True)
        self.building_blocks = _load_building_blocks()

    def is_building_block(self, mol, canonical_smiles: str) -> bool:
        """Simple commercial precursor heuristic: <= 8 heavy atoms or in reference library."""
        return mol.GetNumHeavyAtoms() <= 8 or canonical_smiles in self.building_blocks

    def _one_step(self, mol, target_smiles: str, max_routes: int = 8) -> list[dict]:
        from rdkit import Chem
        from rdkit.Chem import Descriptors, GraphDescriptors

        target_mw = Descriptors.MolWt(mol)
        target_ct = float(GraphDescriptors.BertzCT(mol))
        seen_sets: set[tuple[str, ...]] = set()
        routes: list[dict] = []

        for rule in self.rules:
            if rule.rxn is None:
                continue
            try:
                product_sets = rule.rxn.RunReactants((mol,))
            except Exception:
                continue
            for prod_tuple in product_sets:
                precursors = []
                valid = True
                for pmol in prod_tuple:
                    try:
                        Chem.SanitizeMol(pmol)
                        smi = Chem.MolToSmiles(pmol, canonical=True)
                        # Reject empty, self-loop, or huge artifacts
                        if not smi or smi == target_smiles:
                            valid = False
                            break
                        clean_mol = Chem.MolFromSmiles(smi)
                        if clean_mol is None:
                            valid = False
                            break
                        precursors.append((clean_mol, smi))
                    except Exception:
                        valid = False
                        break
                if not valid or not precursors:
                    continue

                sig = (rule.rule_id,) + tuple(sorted(s for _, s in precursors))
                if sig in seen_sets:
                    continue
                seen_sets.add(sig)

                prec_mw_sum = sum(Descriptors.MolWt(m) for m, _ in precursors)
                atom_economy = round(min(100.0, 100.0 * target_mw / prec_mw_sum), 1) if prec_mw_sum > 0 else 0.0
                max_prec_ct = max(float(GraphDescriptors.BertzCT(m)) for m, _ in precursors)
                complexity_drop = round(target_ct - max_prec_ct, 1)
                bb_flags = [self.is_building_block(m, s) for m, s in precursors]
                all_bb = all(bb_flags)

                # Composite score: favors building-block completion, complexity reduction, high confidence, atom economy
                conf_bonus = 15.0 if rule.confidence == "high" else 5.0
                score = (40.0 if all_bb else 0.0) + max(-20.0, min(40.0, complexity_drop * 0.25)) + conf_bonus + atom_economy * 0.2

                routes.append({
                    "rule_id": rule.rule_id,
                    "name": rule.name,
                    "reagents": rule.reagents,
                    "conditions": rule.conditions,
                    "confidence": rule.confidence,
                    "source": rule.source,
                    "atom_economy_pct": atom_economy,
                    "complexity_drop": complexity_drop,
                    "all_building_blocks": all_bb,
                    "score": round(score, 1),
                    "precursors": [
                        {
                            "smiles": s,
                            "is_building_block": is_bb,
                            "heavy_atoms": m.GetNumHeavyAtoms(),
                            "mol_weight": round(Descriptors.MolWt(m), 2),
                            "drawing": structure(m),
                            "_mol": m,
                        }
                        for (m, s), is_bb in zip(precursors, bb_flags)
                    ],
                })

        routes.sort(key=lambda r: r["score"], reverse=True)
        return routes[:max_routes]

    def plan(self, mol, canonical_smiles: str, max_depth: int = 2, max_routes: int = 6) -> dict:
        """Run recursive retrosynthesis (up to depth 2) and strip internal mol objects."""
        top_routes = self._one_step(mol, canonical_smiles, max_routes=max_routes)
        if not top_routes:
            return {
                "smiles": canonical_smiles,
                "drawing": structure(mol),
                "is_building_block": self.is_building_block(mol, canonical_smiles),
                "routes": [],
                "n_routes": 0,
                "prediction": no_prediction(
                    "no retrosynthetic disconnection matched in data/retro_transforms.csv",
                    "Try a molecule with a classic bond disconnection (ester, amide, ether, ketone, alcohol, biaryl, alkene, nitro, or halide).",
                ),
                "confidence": "medium",
            }

        # Expand step 2 for non-building-block precursors when max_depth >= 2
        for route in top_routes:
            for prec in route["precursors"]:
                pmol = prec.pop("_mol")
                if max_depth >= 2 and not prec["is_building_block"]:
                    sub = self._one_step(pmol, prec["smiles"], max_routes=2)
                    for sr in sub:
                        for sp in sr["precursors"]:
                            sp.pop("_mol", None)
                    prec["next_steps"] = sub
                else:
                    prec["next_steps"] = []

        return {
            "smiles": canonical_smiles,
            "drawing": structure(mol),
            "is_building_block": self.is_building_block(mol, canonical_smiles),
            "n_routes": len(top_routes),
            "routes": top_routes,
            "method": "Rétrosynthèse récursive par déconnexions SMIRKS RDKit + score d'économie d'atomes et complexité BertzCT",
            "source": "Clayden 2e & Carey & Sundberg 5e (data/retro_transforms.csv)",
            "confidence": "high" if any(r["confidence"] == "high" for r in top_routes) else "medium",
        }
