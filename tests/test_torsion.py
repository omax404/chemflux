"""P4 torsion-scan tests: MMFF94 relaxed scan vs textbook conformational data.

Reference (textbook, not memory-derived engine output): butane anti = global
minimum; gauche penalty ~0.9 kcal/mol; eclipsed CH3-H ~3.6-4.0; eclipsed
CH3-CH3 (syn) ~5.0 kcal/mol. Sources: Clayden, Greeves & Warren, Organic
Chemistry 2e (conformational analysis); Halgren, J. Comput. Chem. 1996
(MMFF94 parameters). Tolerances are generous; the ordering assertions are the
primary check.
"""
import pytest

from engine.torsion import default_scan_dihedral, torsion_scan
from rdkit import Chem


@pytest.fixture(scope="module")
def butane_scan():
    return torsion_scan(Chem.MolFromSmiles("CCCC"), None, steps=12)


def energies_by_deg(scan):
    return {f["dihedral_deg"]: f["energy_relative_kcal_per_mol"]
            for f in scan["frames"]}


def test_butane_anti_is_global_minimum(butane_scan):
    assert butane_scan["minimum_deg"] == 180.0
    e = energies_by_deg(butane_scan)
    assert e[180.0] == pytest.approx(0.0, abs=1e-6)


def test_butane_gauche_penalty_matches_textbook(butane_scan):
    """gauche(60) - anti(180) must land in the textbook range 0.4-1.4
    (textbook value ~0.9 kcal/mol; MMFF94 gives ~0.84)."""
    e = energies_by_deg(butane_scan)
    penalty = e[60.0] - e[180.0]
    assert 0.4 < penalty < 1.4, f"gauche penalty {penalty:.2f} out of range"


def test_butane_eclipsed_ordering(butane_scan):
    """Textbook ordering: anti < gauche < eclipsed CH3-H < eclipsed CH3-CH3."""
    e = energies_by_deg(butane_scan)
    assert e[180.0] < e[60.0] < e[120.0] < e[0.0]
    # syn-eclipsed (0 deg) near the textbook ~5 kcal/mol above anti
    assert 3.0 < e[0.0] < 7.0


def test_scan_symmetry(butane_scan):
    """A symmetric molecule gives a periodic profile: E(60)=E(300), E(120)=E(240)."""
    e = energies_by_deg(butane_scan)
    assert e[60.0] == pytest.approx(e[300.0], abs=0.05)
    assert e[120.0] == pytest.approx(e[240.0], abs=0.05)


def test_scan_frames_have_molblocks(butane_scan):
    for frame in butane_scan["frames"][:3]:
        assert "M  END" in frame["molblock"]
        assert "energy_kcal_per_mol" in frame and "dihedral_deg" in frame
    assert len(butane_scan["frames"]) == 12
    assert butane_scan["envelope"]["confidence"] == "high"


def test_auto_dihedral_selection():
    mol = Chem.MolFromSmiles("CCCCO")
    assert default_scan_dihedral(mol) == (0, 1, 2, 3)  # C-C-C-O heavy-atom chain


def test_rigid_molecule_honest_failure():
    """Benzene has no rotatable bond -> structured no-prediction, not a crash."""
    from core.errors import ChemFluxError
    with pytest.raises(ChemFluxError) as err:
        torsion_scan(Chem.MolFromSmiles("c1ccccc1"), None, steps=4)
    assert err.value.code == "NO_PREDICTION"


def test_scan_api_and_error(client):
    r = client.post("/api/3d/scan",
                    json={"input": {"smiles": "CCCC"},
                          "params": {"steps": 8}})
    assert r.status_code == 200
    body = r.get_json()
    assert len(body["frames"]) == 8
    assert body["minimum_deg"] == 180.0

    r = client.post("/api/3d/scan",
                    json={"input": {"smiles": "CCCC"},
                          "params": {"steps": 4, "dihedral": [0, 1, 2]}})
    assert r.status_code == 400
    assert r.get_json()["code"] == "INVALID_INPUT"


def test_ethanol_scan_runs(client):
    r = client.post("/api/3d/scan",
                    json={"input": {"smiles": "CCO"},
                          "params": {"steps": 6}})
    assert r.status_code == 200
    assert len(r.get_json()["frames"]) == 6
