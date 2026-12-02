"""Notebook: JSON-backed experiment storage (P7).

Each notebook is a JSON file in data/notebooks/ capturing the session state:
structure input, computed results, notes and provenance.
"""
import json
import re
import time
from pathlib import Path

from core.errors import ChemFluxError

DEFAULT_DIR = Path(__file__).resolve().parent.parent / "data" / "notebooks"

_SAFE_ID = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")


class NotebookStore:
    def __init__(self, directory: Path = DEFAULT_DIR):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, notebook_id: str) -> Path:
        if not _SAFE_ID.match(notebook_id or ""):
            raise ChemFluxError(
                f"invalid notebook id {notebook_id!r}", "INVALID_INPUT",
                "Use 1-64 characters: letters, digits, '_' or '-'.",
            )
        return self.directory / f"{notebook_id}.json"

    def save(self, notebook_id: str, payload: dict) -> dict:
        path = self._path(notebook_id)
        record = {
            "notebook_id": notebook_id,
            "saved_at": time.strftime("%Y-%m-%d %H:%M:%S UTC",
                                      time.gmtime()),
            "payload": payload,
        }
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False),
                        encoding="utf-8")
        return {"saved": True, "notebook_id": notebook_id,
                "path": str(path.relative_to(path.parent.parent.parent))}

    def get(self, notebook_id: str) -> dict:
        path = self._path(notebook_id)
        if not path.exists():
            raise ChemFluxError(
                f"notebook {notebook_id!r} not found", "NOT_FOUND",
                f"Saved notebooks: {', '.join(n['notebook_id'] for n in self.list()) or '(none)'}",
                status=404,
            )
        return json.loads(path.read_text(encoding="utf-8"))

    def list(self) -> list[dict]:
        out = []
        for path in sorted(self.directory.glob("*.json")):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                out.append({
                    "notebook_id": record.get("notebook_id",
                                              path.stem),
                    "saved_at": record.get("saved_at"),
                    "title": (record.get("payload") or {}).get("title"),
                })
            except Exception:
                continue
        return out

    def delete(self, notebook_id: str) -> dict:
        path = self._path(notebook_id)
        if not path.exists():
            raise ChemFluxError(f"notebook {notebook_id!r} not found",
                                "NOT_FOUND", "Nothing to delete.", status=404)
        path.unlink()
        return {"deleted": True, "notebook_id": notebook_id}
