"""3D structure plugin — multi-conformer ETKDGv3 + MMFF94 Boltzmann ensemble (offline).

Generates a deterministic conformer ensemble (ETKDGv3), minimises with MMFF94 (or UFF
fallback), selects the global lowest-energy conformer as the primary molblock, and
computes 298.15 K Boltzmann population weights across distinct conformers.
"""
import math
from rdkit import Chem
from rdkit.Chem import AllChem

from core.errors import ChemFluxError
from core.result import Result

RT_KCAL_298 = 0.00198720425864083 * 298.15  # 0.59248 kcal/mol


class Structure3DPlugin:
    name = "rdkit-etkdgv3-mmff94-boltzmann"
    kind = "3d"
    description = ("Embed a deterministic ETKDGv3 conformer ensemble, minimise with MMFF94, "
                   "return the global-minimum 3D structure and 298.15 K Boltzmann weights.")
    inputs = {"input": {"smiles | molfile | inchi": "string"},
              "params": {"seed": "int (default 42)", "n_conformers": "int (default 10, max 25)"}}
    outputs = {"molblock": "MDL MOL block of lowest-energy conformer",
               "energy_kcal_per_mol": "float (global minimum MMFF94 energy)",
               "conformers": "[{rank, energy_kcal_per_mol, delta_e_kcal_per_mol, boltzmann_pct}]",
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
        n_confs = max(1, min(25, int(params.get("n_conformers", 10))))
        work = Chem.AddHs(mol_input.mol)

        cids: list[int] = []
        eparams = AllChem.ETKDGv3()
        if max_attempts > 0:
            eparams.randomSeed = seed
            eparams.pruneRmsThresh = 0.35
            cids = list(AllChem.EmbedMultipleConfs(work, numConfs=n_confs, params=eparams))

        if not cids and max_attempts > 0:
            # Fallback to single-conformer retry loop for rigid/small molecules
            for attempt in range(max_attempts):
                eparams.randomSeed = seed + attempt
                cid = AllChem.EmbedMolecule(work, eparams)
                if cid == 0:
                    cids = [0]
                    break
        if not cids:
            raise ChemFluxError(
                f"could not generate a 3D conformer for {mol_input.canonical_smiles!r}",
                "NO_CONFORMER",
                "Single-atom species, very strained systems or molecules RDKit cannot "
                "embed return no conformer. Try a neutral organic molecule.",
                status=422,
            )

        mmff_props = AllChem.MMFFGetMoleculeProperties(work)
        energies: list[tuple[int, float]] = []
        if mmff_props is not None:
            ff_name = "MMFF94"
            method = f"ETKDGv3 ensemble ({len(cids)} conf.) + MMFF94 optimisation"
            for cid in cids:
                ff = AllChem.MMFFGetMoleculeForceField(work, mmff_props, confId=cid)
                ff.Minimize(maxIts=1000)
                energies.append((cid, float(ff.CalcEnergy())))
        else:
            ff_name = "UFF"
            method = f"ETKDGv3 ensemble ({len(cids)} conf.) + UFF optimisation (MMFF94 unavailable)"
            for cid in cids:
                ff = AllChem.UFFGetMoleculeForceField(work, confId=cid)
                ff.Minimize(maxIts=1000)
                energies.append((cid, float(ff.CalcEnergy())))

        energies.sort(key=lambda t: t[1])
        # Deduplicate near-identical energy conformers (within 0.05 kcal/mol)
        unique: list[tuple[int, float]] = []
        for cid, e in energies:
            if not unique or abs(e - unique[-1][1]) >= 0.05:
                unique.append((cid, e))

        best_cid, best_e = unique[0]
        raw_weights = [math.exp(-(e - best_e) / RT_KCAL_298) for _, e in unique]
        z_sum = sum(raw_weights) or 1.0
        conformers = [
            {
                "rank": idx + 1,
                "energy_kcal_per_mol": round(e, 3),
                "delta_e_kcal_per_mol": round(e - best_e, 3),
                "boltzmann_pct": round(100.0 * w / z_sum, 1),
            }
            for idx, ((_, e), w) in enumerate(zip(unique[:6], raw_weights[:6]))
        ]

        # Compute Gasteiger partial charges for 3D ESP surface coloring
        AllChem.ComputeGasteigerCharges(work)
        partial_charges = []
        for atom in work.GetAtoms():
            try:
                q = float(atom.GetProp("_GasteigerCharge"))
                if math.isnan(q) or math.isinf(q):
                    q = 0.0
            except Exception:
                q = 0.0
            partial_charges.append({
                "idx": atom.GetIdx(),
                "symbol": atom.GetSymbol(),
                "q": round(q, 4),
            })

        molblock = Chem.MolToMolBlock(work, confId=best_cid)
        confidence = "high" if ff_name == "MMFF94" else "low"
        return {
            "molblock": molblock,
            "energy_kcal_per_mol": round(best_e, 3),
            "method": method,
            "force_field": ff_name,
            "seed": seed,
            "n_conformers_evaluated": len(cids),
            "conformers": conformers,
            "partial_charges": partial_charges,
            "envelope": Result(
                value=round(best_e, 3), units="kcal/mol", method=method,
                source=f"rdkit 2026.09.2 ({ff_name}); seed={seed} (deterministic, T=298.15 K Boltzmann + Gasteiger ESP)",
                confidence=confidence,
            ).to_dict(),
        }
