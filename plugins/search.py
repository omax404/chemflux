"""Search plugin — refactored from the legacy /api/search endpoint.

The molecule library now lives in data/molecules.csv with a source column
(PubChem CID) instead of being hardcoded.
"""
import csv
from pathlib import Path

from rdkit import Chem

from core.errors import ChemFluxError, invalid_smiles
from engine.draw import structure

DEFAULT_LIBRARY_CSV = Path(__file__).resolve().parent.parent / "data" / "molecules.csv"


class SearchPlugin:
    name = "library-substructure"
    kind = "search"
    description = ("Substructure search over the local reference library "
                   "(data/molecules.csv). Both molecule and query must be present "
                   "in a library entry for it to hit (legacy contract).")
    inputs = {"input": {"smiles | molfile | inchi": "string"},
              "params": {"query": "SMILES substructure to require"}}
    outputs = {"matches": "bool", "count": "int", "hits": "[{name, smiles, cas, source}]",
               "library_size": "int"}
    confidence_rules = {"high": "exact substructure match against curated library",
                        "medium": "not used", "low": "not used"}
    cost = "milliseconds"

    def __init__(self, library_csv: Path = DEFAULT_LIBRARY_CSV):
        self.library_csv = Path(library_csv)
        self.library: list[dict] = []
        self._load()

    def _load(self) -> None:
        self.library = []
        with open(self.library_csv, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if not row.get("name"):
                    continue
                mol = Chem.MolFromSmiles(row["smiles"])
                if mol is None:
                    continue
                self.library.append({
                    "name": row["name"].strip(),
                    "smiles": row["smiles"].strip(),
                    "cas": (row.get("cas") or "").strip(),
                    "source": (row.get("source") or "").strip(),
                    "_mol": mol,
                })

    def run(self, mol_input, params: dict) -> dict:
        query_raw = (params or {}).get("query", "").strip()
        if not query_raw:
            raise ChemFluxError(
                "missing 'query' parameter", "INVALID_INPUT",
                'Provide the substructure to search for, e.g. {"params": {"query": "c1ccccc1"}}',
            )
        qmol = Chem.MolFromSmiles(query_raw)
        if qmol is None:
            raise invalid_smiles(query_raw)
        hits = []
        for entry in self.library:
            if entry["_mol"].HasSubstructMatch(mol_input.mol) and \
               entry["_mol"].HasSubstructMatch(qmol):
                hits.append({**{k: v for k, v in entry.items() if not k.startswith("_")},
                             "drawing": structure(entry["_mol"])})
        return {
            "matches": len(hits) > 0,
            "count": len(hits),
            "hits": hits,
            "library_size": len(self.library),
        }
