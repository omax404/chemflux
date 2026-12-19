"""Multi-modal Spectroscopy plugin: IR, 1H NMR, and High-Resolution Mass Spectrometry."""
from engine.draw import structure
from engine.spectro import SpectroEngine


class SpectroPlugin:
    name = "spectro-multimodal-v2"
    kind = "spectro"
    description = ("Predicts IR functional-group bands & transmittance curve (Silverstein 8e), "
                   "symmetry-grouped 1H NMR shifts & (n+1) multiplets (400 MHz), and exact "
                   "HRMS isotopic envelopes + diagnostic EI-MS fragments.")
    inputs = {
        "input": {"smiles": "or molblock / inchi"},
        "params": {"mode": "all (default) | ir | hnmr | ms"},
    }
    outputs = {
        "smiles": "canonical SMILES",
        "ir": "IR bands + 4000–400 cm^-1 transmittance curve",
        "hnmr": "1H NMR signals (shift, integration, multiplicity) + 12–0 ppm curve",
        "ms": "monoisotopic mass, adducts, exact isotope cluster, EI-MS fragments",
    }
    confidence_rules = {
        "high": "HRMS monoisotopic mass and isotopic convolution are exact (IUPAC 2021)",
        "medium": "IR and 1H NMR use empirical correlation tables (Silverstein 8e / Pretsch 4e)",
        "low": "not used",
    }
    cost = "milliseconds"

    def __init__(self, engine: SpectroEngine | None = None):
        self._engine = engine or SpectroEngine()

    def run(self, mol_input, params: dict) -> dict:
        mode = (params or {}).get("mode", "all").strip().lower() or "all"
        if mode == "ir":
            result = self._engine.predict_ir(mol_input.mol)
        elif mode == "hnmr":
            result = self._engine.predict_hnmr(mol_input.mol)
        elif mode == "c13nmr":
            result = self._engine.predict_c13nmr(mol_input.mol)
        elif mode == "ms":
            result = self._engine.predict_ms(mol_input.mol)
        else:
            result = self._engine.predict_all(mol_input.mol)
        result["smiles"] = mol_input.canonical_smiles
        result["drawing"] = structure(mol_input.mol)
        return result
