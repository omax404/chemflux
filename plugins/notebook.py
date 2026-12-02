"""Notebook plugin: save/list/load/delete experiment records (JSON files)."""
from core.errors import ChemFluxError
from core.notebook import NotebookStore


class NotebookPlugin:
    name = "notebook-json"
    kind = "notebook"
    description = ("Save, list, load and delete experiment notebooks "
                   "(JSON files under data/notebooks/).")
    inputs = {"params": {"mode": "save | list | get | delete",
                         "notebook_id": "string", "payload": "object (save)"}}
    outputs = {"save": "confirmation", "list": "[{notebook_id, saved_at}]",
               "get": "full record", "delete": "confirmation"}
    confidence_rules = {"high": "exact file storage", "medium": "not used",
                        "low": "not used"}
    cost = "free"

    def __init__(self, store: NotebookStore | None = None):
        self._store = store or NotebookStore()

    def run(self, mol_input, params: dict) -> dict:
        mode = (params or {}).get("mode", "list")
        if mode == "save":
            payload = params.get("payload")
            if not isinstance(payload, dict):
                raise ChemFluxError(
                    "save needs a payload object", "INVALID_INPUT",
                    'Provide "payload": {"title": ..., "smiles": ..., ...}.',
                )
            return self._store.save(params.get("notebook_id", ""), payload)
        if mode == "list":
            return {"notebooks": self._store.list()}
        if mode == "get":
            return self._store.get(params.get("notebook_id", ""))
        if mode == "delete":
            return self._store.delete(params.get("notebook_id", ""))
        raise ChemFluxError(
            f"unknown mode {mode!r}", "INVALID_INPUT",
            "Use mode=save, list, get or delete.",
        )
