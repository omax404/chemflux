"""3D structure plugin — refactored from the legacy /api/3d endpoint.

Generates an ETKDGv3 conformer and optimises it with MMFF94, fully offline.
Success contract preserved: {"molblock", "energy_kcal_per_mol", "method"}.
"""
from rdkit import Chem
from rdkit.Chem import AllChem

from core.errors import ChemFluxError
from core.result import Result


class Structure3DPlugin:
    name = "rdkit-etkdgv3-mmff94"
    kind = "3d"
    description = ("Embed a 3D conformer (ETKDGv3) and minimise it with MMFF94; "
                   "deterministic for a fixed seed.")
    inputs = {"input": {"smiles | molfile | inchi": "string"},
              "params": {"seed": "int (default 42)", "max_attempts": "int (default 10)"}}
    outputs = {"molblock": "MDL MOL block with 3D coordinates",
               "energy_kcal_per_mol": "float (MMFF94 energy)",
               "envelope": "provenance"}
    confidence_rules = {
        "high": "MMFF94 is parameterised for common organic CHONX molecules",
        "medium": "strained rings, unusual valences and metals are not parameterised",
        "low": "molecules with atoms outside MMFF94 coverage (falls back to UFF)",
    }
    cost = "milliseconds to seconds"

    def run(self, mol_input, params: dict) -> dict:
        seed = int(params.get("seed", 42))
        max_attempts = max(0, int(params.get("max_attempts", 10)))
        work = Chem.AddHs(mol_input.mol)
        cid = -1
        eparams = AllChem.ETKDGv3()
        for attempt in range(max_attempts):
            eparams.randomSeed = seed + attempt
            cid = AllChem.EmbedMolecule(work, eparams)
            if cid == 0:
                break
        if cid != 0:
            raise ChemFluxError(
                f"could not generate a 3D conformer for {mol_input.canonical_smiles!r}",
                "NO_CONFORMER",
                "Single-atom species, very strained systems or molecules RDKit cannot "
                "embed return no conformer. Try a neutral organic molecule.",
                status=422,
            )
        mmff_props = AllChem.MMFFGetMoleculeProperties(work)
        if mmff_props is not None:
            ff = AllChem.MMFFGetMoleculeForceField(work, mmff_props)
            ff.Minimize(maxIts=2000)
            energy = float(ff.CalcEnergy())
            method = "ETKDGv3 embedding + MMFF94 optimisation"
            ff_name = "MMFF94"
        else:  # UFF fallback for molecules outside MMFF94 parameterisation
            ff = AllChem.UFFGetMoleculeForceField(work)
            ff.Minimize(maxIts=2000)
            energy = float(ff.CalcEnergy())
            method = "ETKDGv3 embedding + UFF optimisation (MMFF94 unavailable)"
            ff_name = "UFF"
        molblock = Chem.MolToMolBlock(work)
        confidence = "high" if ff_name == "MMFF94" else "low"
        return {
            "molblock": molblock,
            "energy_kcal_per_mol": round(energy, 3),
            "method": method,
            "force_field": ff_name,
            "seed": seed,
            "envelope": Result(
                value=round(energy, 3), units="kcal/mol", method=method,
                source=f"rdkit 2026.09.2 ({ff_name}); seed={seed} (deterministic)",
                confidence=confidence,
            ).to_dict(),
        }
