"""chemflux-pro app factory (v0.8.0).

- All endpoints run through the plugin registry; success contracts are preserved.
- Every failure returns {error, code, hint}.
- Serves the prebuilt Vite frontend from frontend/dist (offline after install).
- All filesystem paths resolve relative to this module so CWD never breaks routes.
"""
import mimetypes
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from core.errors import ChemFluxError
from core.plugin import PluginRegistry
from engine.reactions import ReactionEngine
from engine.thermo import ThermoData
from plugins.analyse import AnalysePlugin
from plugins.equilibrium import EquilibriumPlugin
from plugins.kinetics import KineticsPlugin
from plugins.huckel import HuckelPlugin
from plugins.lab import LabPlugin
from plugins.mech_gen import MechGenPlugin
from plugins.notebook import NotebookPlugin
from plugins.predict import PredictPlugin
from plugins.props import PropsPlugin
from plugins.retrosynthesis import RetrosynthesisPlugin
from plugins.search import SearchPlugin
from plugins.spectro import SpectroPlugin
from plugins.stereo import StereoPlugin
from plugins.stoich import StoichPlugin
from plugins.structure3d import Structure3DPlugin
from plugins.thermo import ThermoPlugin

APP_VERSION = "4.0.0"
ROOT = Path(__file__).resolve().parent
DIST_DIR = ROOT / "frontend" / "dist"
LEARN_DIR = ROOT / "data" / "learn"

mimetypes.add_type("application/wasm", ".wasm")


def build_registry() -> PluginRegistry:
    engine = ReactionEngine()          # data/reactions.csv, loaded at startup
    registry = PluginRegistry()
    registry.register(PropsPlugin())
    registry.register(Structure3DPlugin())
    registry.register(PredictPlugin(engine))
    registry.register(SearchPlugin())
    registry.register(AnalysePlugin(registry, engine))
    registry.register(ThermoPlugin(ThermoData()))
    registry.register(EquilibriumPlugin())
    registry.register(LabPlugin())
    registry.register(KineticsPlugin())
    registry.register(SpectroPlugin())
    registry.register(HuckelPlugin())
    registry.register(RetrosynthesisPlugin())
    registry.register(MechGenPlugin())
    registry.register(StereoPlugin())
    registry.register(StoichPlugin())
    registry.register(NotebookPlugin())
    return registry


def create_app(registry: PluginRegistry | None = None) -> Flask:
    # static_folder=None: we serve the Vite build ourselves (see the catch-all
    # routes below) so that /api/* routing is fully under our control.
    app = Flask(__name__, static_folder=None)
    app.config["JSON_SORT_KEYS"] = False
    registry = registry or build_registry()
    app.extensions["registry"] = registry

    # ---------- structured errors: every failure returns {error, code, hint} ----
    @app.errorhandler(ChemFluxError)
    def handle_chemflux_error(err: ChemFluxError):
        return jsonify(err.payload()), err.status

    @app.errorhandler(ValueError)
    def handle_value_error(err: ValueError):
        return jsonify({"error": str(err), "code": "INVALID_INPUT",
                        "hint": "Check the request payload and try again."}), 400

    @app.errorhandler(404)
    def handle_404(_err):
        return jsonify({"error": "endpoint not found", "code": "NOT_FOUND",
                        "hint": "See GET /api/plugins for available endpoints."}), 404

    @app.errorhandler(405)
    def handle_405(_err):
        return jsonify({"error": "method not allowed on this endpoint",
                        "code": "METHOD_NOT_ALLOWED",
                        "hint": "Use POST with a JSON body for analysis endpoints."}), 405

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        if app.config.get("TESTING"):
            raise err
        app.logger.exception("unhandled error")
        return jsonify({"error": f"unexpected server error: {err}",
                        "code": "INTERNAL",
                        "hint": "Please report this with the request that caused it."}), 500

    # ---------------------------------------------------------------- API ----
    def json_body() -> dict:
        body = request.get_json(force=True, silent=True)
        if body is None:
            raise ChemFluxError(
                "request body is not valid JSON", "INVALID_INPUT",
                "Send Content-Type: application/json with a JSON object body.",
            )
        return body

    @app.get("/api/health")
    def api_health():
        return jsonify({
            "status": "ok", "app": "chemflux-universal", "version": APP_VERSION,
            "plugin_kinds": registry.kinds(),
            "reaction_rules": len(registry.get("predict")._engine.rules),
        })

    @app.get("/api/plugins")
    def api_plugins():
        return jsonify({"plugins": registry.metadata()})

    @app.post("/api/props")
    def api_props():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("props", mol_input, body.get("params", {})))

    @app.post("/api/3d")
    def api_3d():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("3d", mol_input, body.get("params", {})))

    @app.post("/api/predict")
    def api_predict():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("predict", mol_input, body.get("params", {})))

    @app.get("/api/predict/report")
    def api_predict_report():
        """Per-family coverage/precision on the held-out test set (policy §4)."""
        from engine.metrics import held_out_report
        report = held_out_report(registry.get("predict")._engine)
        return jsonify({
            "policy": "per-family coverage (fired/n) and precision (correct/fired); "
                      "no blended accuracy is reported",
            "test_set": "tests/data/reactions_test.csv (held-out, textbook-derived)",
            "n_cases": sum(f["n_cases"] for f in report["families"].values()),
            "families": report["families"],
        })

    @app.post("/api/3d/scan")
    def api_3d_scan():
        body = json_body()
        mol_input = MolInput_from(body)
        params = body.get("params", {})
        dihedral = params.get("dihedral")
        if dihedral is not None and (
                not isinstance(dihedral, list) or len(dihedral) != 4
                or not all(isinstance(x, int) for x in dihedral)):
            raise ChemFluxError(
                "'dihedral' must be a list of 4 atom indices", "INVALID_INPUT",
                'Example: {"dihedral": [0, 1, 2, 3]} (0-based indices).')
        from engine.torsion import torsion_scan
        return jsonify(torsion_scan(
            mol_input.mol, tuple(dihedral) if dihedral else None,
            steps=int(params.get("steps", 36)),
            start_deg=float(params.get("start_deg", 0.0)),
        ))

    @app.post("/api/thermo")
    def api_thermo():
        body = json_body()
        return jsonify(registry.run("thermo", None, body.get("params", {})))

    @app.post("/api/equilibrium")
    def api_equilibrium():
        body = json_body()
        return jsonify(registry.run("equilibrium", None, body.get("params", {})))

    @app.post("/api/lab")
    def api_lab():
        body = json_body()
        return jsonify(registry.run("lab", None, body.get("params", {})))

    @app.get("/api/lab/species")
    def api_lab_species():
        return jsonify({"species": registry.get("lab").species_list()})

    @app.post("/api/kinetics")
    def api_kinetics():
        body = json_body()
        return jsonify(registry.run("kinetics", None, body.get("params", {})))

    @app.post("/api/stoich")
    def api_stoich():
        body = json_body()
        return jsonify(registry.run("stoich", None, body.get("params", {})))

    @app.post("/api/spectro")
    def api_spectro():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("spectro", mol_input, body.get("params", {})))

    @app.post("/api/huckel")
    def api_huckel():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("huckel", mol_input, body.get("params", {})))

    @app.post("/api/retro")
    def api_retro():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("retro", mol_input, body.get("params", {})))

    @app.post("/api/mechgen")
    def api_mechgen():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("mechgen", mol_input, body.get("params", {})))

    @app.post("/api/stereo")
    def api_stereo():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("stereo", mol_input, body.get("params", {})))

    @app.post("/api/notebook")
    def api_notebook():
        body = json_body()
        return jsonify(registry.run("notebook", None, body.get("params", {})))

    @app.get("/api/learn/<topic>")
    def api_learn(topic: str):
        path = LEARN_DIR / f"{topic}.json"
        if not path.exists() or ".." in topic or "/" in topic or "\\" in topic:
            return jsonify({"error": f"no learning content for {topic!r}",
                            "code": "NOT_FOUND",
                            "hint": "Topics: " + ", ".join(
                                sorted(p.stem for p in LEARN_DIR.glob("*.json")))
                            }), 404
        return send_from_directory(LEARN_DIR, f"{topic}.json")

    @app.post("/api/search")
    def api_search():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("search", mol_input, body.get("params", {})))

    @app.post("/api/analyse")
    def api_analyse():
        body = json_body()
        mol_input = MolInput_from(body)
        return jsonify(registry.run("analyse", mol_input, body.get("params", {})))

    # ------------------------------------------------------------ frontend ----
    API_PATHS = {
        "api/health", "api/plugins", "api/props", "api/3d", "api/3d/scan",
        "api/predict", "api/predict/report", "api/search", "api/analyse",
        "api/thermo", "api/equilibrium", "api/lab", "api/lab/species",
        "api/kinetics", "api/spectro", "api/huckel", "api/retro",
        "api/mechgen", "api/stereo", "api/stoich", "api/notebook",
    }

    def api_path_fallback(path: str, allowed_status: int):
        if path in API_PATHS:
            return jsonify({"error": "method not allowed on this endpoint",
                            "code": "METHOD_NOT_ALLOWED",
                            "hint": "Use POST with a JSON body for analysis "
                                    "endpoints."}), allowed_status
        return jsonify({"error": "endpoint not found", "code": "NOT_FOUND",
                        "hint": "See GET /api/plugins for available endpoints."}), 404

    @app.get("/")
    def index():
        return send_from_directory(DIST_DIR, "index.html")

    @app.get("/<path:path>")
    def assets(path: str):
        if path.startswith("api/"):
            return api_path_fallback(path, 405)
        resp = send_from_directory(DIST_DIR, path)
        if path.endswith((".js", ".css")) and "-" in path:
            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp

    @app.post("/<path:path>")
    def unknown_post(path: str):
        return api_path_fallback(path, 405)

    return app


def MolInput_from(body: dict):
    from core.molecule import MolInput
    return MolInput.from_request(body)


def main():
    create_app().run(host="127.0.0.1", port=5001)


if __name__ == "__main__":
    main()
