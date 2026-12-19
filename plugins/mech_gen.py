"""Dynamic Mechanism Generator plugin: generates real step-by-step RDKit intermediates."""
from core.errors import ChemFluxError
from engine.mech_gen import generate_mechanism


class MechGenPlugin:
    name = "dynamic-mechanism-v1"
    kind = "mechgen"
    description = ("Dynamically generates step-by-step elementary organic mechanisms (SN2, SN1, "
                   "SNAc tetrahedral intermediate, carbonyl addition, Markovnikov alkene AdE, "
                   "epoxide ring-opening, acid-base) with real RDKit intermediate structures.")
    inputs = {"input": {"smiles | molfile | inchi": "substrate"},
              "params": {"reagent": "reagent SMILES (e.g. [OH-], [C-]#N, N, CCO, Br, C[Mg]Br)"}}
    outputs = {"steps": "[{step, title, curved_arrows, reactants, products, charge_conserved}]"}
    confidence_rules = {
        "high": "textbook elementary steps with verified RDKit intermediates and charge conservation",
        "medium": "competing pathways (e.g. E2 vs SN2) depend on temperature and solvent",
        "low": "invalid reagent SMILES",
    }
    cost = "milliseconds"

    def run(self, mol_input, params: dict) -> dict:
        reagent = ((params or {}).get("reagent") or "").strip()
        if not reagent:
            raise ChemFluxError(
                "missing 'reagent' SMILES parameter",
                "INVALID_INPUT",
                "Provide a reagent SMILES such as [OH-], [C-]#N, N, CN, CCO, O, Br, or C[Mg]Br.",
            )
        return generate_mechanism(mol_input.mol, mol_input.canonical_smiles, reagent)
