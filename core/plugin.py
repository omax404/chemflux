"""Plugin protocol.

Every plugin declares: name, inputs, outputs, confidence rules and cost.
Adding a new plugin or reaction rule must require ZERO changes to core/.
"""
from typing import Protocol


class Plugin(Protocol):
    name: str
    kind: str          # one plugin per kind is selected by the registry
    description: str
    inputs: dict       # documented request schema
    outputs: dict      # documented response schema
    confidence_rules: dict  # e.g. {"high": "...", "medium": "...", "low": "..."}
    cost: str          # e.g. "free" | "fast" | "seconds"

    def run(self, mol_input, params: dict) -> dict: ...


class PluginRegistry:
    """Registry of plugins keyed by kind. Core code never imports plugins."""

    def __init__(self):
        self._by_kind: dict = {}
        self._extras: list = []  # plugins registered under kinds beyond the core set

    def register(self, plugin) -> None:
        if plugin.kind in self._by_kind:
            raise ValueError(f"a plugin of kind {plugin.kind!r} is already registered")
        self._by_kind[plugin.kind] = plugin

    def get(self, kind: str):
        return self._by_kind.get(kind)

    def kinds(self) -> list:
        return sorted(self._by_kind)

    def metadata(self) -> list:
        """Public description of every registered plugin."""
        return [
            {
                "name": p.name,
                "kind": p.kind,
                "description": p.description,
                "inputs": p.inputs,
                "outputs": p.outputs,
                "confidence_rules": p.confidence_rules,
                "cost": p.cost,
            }
            for p in self._by_kind.values()
        ]

    def run(self, kind: str, mol_input, params: dict) -> dict:
        plugin = self._by_kind.get(kind)
        if plugin is None:
            from .errors import ChemFluxError
            raise ChemFluxError(
                f"no plugin for kind {kind!r}", "NOT_FOUND",
                f"Available plugin kinds: {', '.join(self.kinds())}",
                status=404,
            )
        return plugin.run(mol_input, params or {})
