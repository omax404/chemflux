"""Plugin registry: extensibility contract (zero core changes to add a plugin)."""
import pytest

from core.errors import ChemFluxError
from core.plugin import PluginRegistry


def test_all_kinds_registered(app):
    assert app.extensions["registry"].kinds() == \
        ["3d", "analyse", "equilibrium", "huckel", "kinetics", "lab", "mechgen",
         "notebook", "predict", "props", "retro", "search", "spectro", "stereo",
         "stoich", "thermo"]


def test_metadata_declares_contract(app):
    for meta in app.extensions["registry"].metadata():
        assert meta["inputs"] and meta["outputs"]
        assert set(meta["confidence_rules"]) >= {"high"}
        assert meta["cost"]


def test_unknown_kind_is_structured_404(client):
    r = client.post("/api/nope", data="{}", content_type="application/json")
    assert r.status_code == 404
    body = r.get_json()
    assert body["code"] == "NOT_FOUND" and "hint" in body


def test_new_plugin_needs_zero_core_changes():
    """A third-party plugin can be registered and run without touching core/."""

    class DummyPlugin:
        name = "dummy"
        kind = "dummy-kind"
        description = "example third-party plugin"
        inputs = {}
        outputs = {}
        confidence_rules = {"high": "always"}
        cost = "free"

        def run(self, mol_input, params):
            return {"ok": True}

    registry = PluginRegistry()
    registry.register(DummyPlugin())
    assert registry.run("dummy-kind", None, {}) == {"ok": True}

    with pytest.raises(ChemFluxError):
        registry.run("missing-kind", None, {})
