"""3D conformer tests: RDKit ETKDGv3 + MMFF94 reference behaviour.

Expected values are RDKit reference behaviour (deterministic for a fixed seed)
and published MMFF94 equilibrium bond lengths.
Source: rdkit 2026.09.2 ETKDGv3/MMFF94; MMFF94 C(sp3)-C(sp3) equilibrium length
about 1.51 A (Halgren, J. Comput. Chem. 1996).
"""
import pytest
from rdkit import Chem
from rdkit.Chem import rdMolTransforms


def test_3d_ethanol_structure_and_energy(post):
    r = post("/api/3d", {"input": {"smiles": "CCO"}})
    assert r.status_code == 200
    body = r.get_json()
    mol = Chem.MolFromMolBlock(body["molblock"])
    assert mol is not None
    conf = mol.GetConformer()
    assert conf.Is3D()
    assert isinstance(body["energy_kcal_per_mol"], float)
    assert body["envelope"]["confidence"] == "high"
    assert "MMFF94" in body["method"]


def test_3d_is_deterministic_for_fixed_seed(post):
    e1 = post("/api/3d", {"input": {"smiles": "c1ccccc1"}}).get_json()["energy_kcal_per_mol"]
    e2 = post("/api/3d", {"input": {"smiles": "c1ccccc1"}}).get_json()["energy_kcal_per_mol"]
    assert e1 == e2, "same seed must give identical MMFF94 energy"


def test_3d_bond_lengths_in_mmff_range(post):
    """All C(sp3)-C(sp3) bonds of ethanol must land in the MMFF94 equilibrium range."""
    r = post("/api/3d", {"input": {"smiles": "CCO"}})
    mol = Chem.MolFromMolBlock(r.get_json()["molblock"])
    conf = mol.GetConformer()
    for bond in mol.GetBonds():
        if {bond.GetBeginAtom().GetAtomicNum(), bond.GetEndAtom().GetAtomicNum()} == {6} \
                and bond.GetBondTypeAsDouble() == 1.0:
            length = rdMolTransforms.GetBondLength(
                conf, bond.GetBeginAtomIdx(), bond.GetEndAtomIdx())
            assert 1.40 < length < 1.65, f"C-C bond {length:.3f} A outside MMFF94 range"


def test_3d_min_atom_separation(post):
    """No two non-bonded atoms may be closer than 1.2 A (no clash)."""
    r = post("/api/3d", {"input": {"smiles": "CCCC"}})
    mol = Chem.MolFromMolBlock(r.get_json()["molblock"])
    conf = mol.GetConformer()
    n = mol.GetNumAtoms()
    for i in range(n):
        for j in range(i + 1, n):
            a, b = conf.GetAtomPosition(i), conf.GetAtomPosition(j)
            dist2 = (a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2
            assert dist2 > 1.2 ** 2, f"atoms {i},{j} clash at {dist2 ** 0.5:.2f} A"


def test_3d_zwitterion_glycine(post):
    r = post("/api/3d", {"input": {"smiles": "NCC(=O)O"}})
    assert r.status_code == 200


def test_3d_no_conformer_is_structured_error(post):
    """Embedding with max_attempts=0 must fail with a structured error, not crash."""
    r = post("/api/3d", {"input": {"smiles": "CCO"}, "params": {"max_attempts": 0}})
    assert r.status_code == 422
    body = r.get_json()
    assert body["code"] == "NO_CONFORMER" and body["hint"]
