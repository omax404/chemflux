"""Hückel Molecular Orbital (HMO) & pi-conjugation plugin."""
from engine.draw import structure
from engine.huckel import compute_huckel


class HuckelPlugin:
    name = "huckel-mo-v1"
    kind = "huckel"
    description = ("Exact Streitwieser-parameterized Hückel Molecular Orbital (HMO) solver: "
                   "pi-orbital energies, HOMO/LUMO gap, UV-Vis lambda_max estimate, 4n+2 "
                   "aromaticity, Coulson pi-bond orders, and pi-electron densities.")
    inputs = {"input": {"smiles | molfile | inchi": "string"}}
    outputs = {
        "smiles": "canonical SMILES",
        "orbitals": "[{index, energy_beta, occupancy, tag, coefficients}]",
        "atoms": "[{label, role, pi_density, net_pi_charge}]",
        "bonds": "[{atoms, pi_bond_order}]",
    }
    confidence_rules = {
        "high": "not used (HMO neglects sigma-framework and electron-electron repulsion)",
        "medium": "exact Jacobi diagonalization of Streitwieser (1961) HMO Hamiltonian",
        "low": "not used",
    }
    cost = "milliseconds"

    def run(self, mol_input, params: dict) -> dict:
        result = compute_huckel(mol_input.mol)
        result["smiles"] = mol_input.canonical_smiles
        result["drawing"] = structure(mol_input.mol)
        return result
