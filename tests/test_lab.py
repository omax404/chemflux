"""P5 virtual-lab tests.

Constants: pKa 4.74 (GWU table, data/pka.csv), Ksp values (UMass table,
data/solubility.csv). Textbook anchor checks use generous tolerances; several
tests are math identities (e.g. half-equivalence pH = pKa).
"""
import math

import pytest

from engine import lab
from engine.lab import Mixture, lab_state, load_species


@pytest.fixture(scope="module")
def reg():
    return load_species()


def state(contents, volume=1.0, reg=None):
    return lab_state(Mixture(volume, dict(contents)), reg or load_species())


def test_species_registry_rows_have_sources():
    for sp, entry in load_species().items():
        assert entry["source"].strip(), sp


def test_strong_acid_base_neutralisation(reg):
    """0.01 mol HCl + 0.01 mol NaOH in 1 L -> exactly neutral (identity)."""
    assert state([("HCl", 0.01), ("NaOH", 0.01)], reg=reg)["ph"]["ph"] == \
        pytest.approx(7.0, abs=0.01)


def test_excess_strong_base(reg):
    """0.1 mol NaOH in 1 L -> 0.1 M OH- -> pH 13.00 (definition)."""
    assert state([("NaOH", 0.1)], reg=reg)["ph"]["ph"] == \
        pytest.approx(13.0, abs=0.01)


def test_weak_acid_solution(reg):
    """0.1 M acetic acid: exact solver agrees with the closed form."""
    s = state([("CH3COOH", 0.1)], reg=reg)
    ka = 10 ** (-4.74)
    h = (math.sqrt(ka * ka + 4 * ka * 0.1) - ka) / 2
    assert s["ph"]["ph"] == pytest.approx(-math.log10(h), abs=0.005)


def test_buffer_at_pka(reg):
    """Equal acid/conjugate base: pH = pKa exactly (HH identity)."""
    s = state([("CH3COOH", 0.1), ("CH3COONa", 0.1)], reg=reg)
    assert s["ph"]["ph"] == pytest.approx(4.74, abs=0.01)
    assert s["ph"]["confidence"] == "medium"  # HH: activity effects neglected


def test_salt_of_weak_acid_hydrolysis(reg):
    """0.1 M NaOAc: pH = 7 + 0.5(pKa + log C) = 8.87 (textbook formula)."""
    s = state([("CH3COONa", 0.1)], reg=reg)
    expected = 7 + 0.5 * (4.74 + math.log10(0.1))
    assert s["ph"]["ph"] == pytest.approx(expected, abs=0.03)


def test_agcl_precipitation(reg):
    """Ag+ 1e-4 M + Cl- 1e-2 M: AgCl precipitates; leftover Ag+ = Ksp/[Cl-].
    (Ksp 1.8e-10, UMass table, sourced)"""
    s = state([("AgNO3", 1e-4), ("NaCl", 1e-2)], reg=reg)
    assert any(p["precipitate"] == "AgCl" for p in s["precipitates"])
    ag_left = float(s["ions_M"]["Ag+(aq)"])
    assert ag_left == pytest.approx(1.8e-10 / 1e-2, rel=0.15)


def test_no_precipitation_below_ksp(reg):
    s = state([("AgNO3", 1e-9), ("NaCl", 1e-9)], reg=reg)
    assert s["precipitates"] == []
    assert "Ag+(aq)" in s["ions_M"]


def test_bas04_precipitation(reg):
    s = state([("BaCl2", 1e-3), ("Na2SO4", 1e-2)], reg=reg)
    assert any(p["precipitate"] == "BaSO4" for p in s["precipitates"])


def test_unknown_species_structured(reg):
    from core.errors import ChemFluxError
    with pytest.raises(ChemFluxError) as err:
        state([("Unobtainium", 1.0)], reg=reg)
    assert err.value.code == "UNKNOWN_SPECIES"


def test_titration_strong_strong(reg):
    """0.01 mol HCl titrated with 1 M NaOH: V_eq = 0.010 L; pH(V_eq) = 7."""
    t = lab.titrate({"volume_l": 0.1,
                     "contents": [{"species": "HCl", "moles": 0.01}]},
                    {"species": "NaOH", "concentration_M": 1.0},
                    increments=22)
    assert t["equivalence_volume_l"] == pytest.approx(0.01, abs=1e-9)
    near = min(t["curve"], key=lambda p: abs(p["volume_added_l"] - 0.01))
    assert near["ph"] == pytest.approx(7.0, abs=0.05)


def test_titration_weak_acid_half_equivalence_is_pka(reg):
    """Half-equivalence point: pH = pKa exactly (HH identity, textbook)."""
    t = lab.titrate({"volume_l": 0.1,
                     "contents": [{"species": "CH3COOH", "moles": 0.01}]},
                    {"species": "NaOH", "concentration_M": 1.0},
                    increments=22)
    assert t["equivalence_volume_l"] == pytest.approx(0.01, abs=1e-9)
    half = min(t["curve"], key=lambda p: abs(p["volume_added_l"] - 0.005))
    assert half["ph"] == pytest.approx(4.74, abs=0.05)


def test_titration_weak_acid_equivalence_ph(reg):
    """pH at V_eq for 0.1 M acetate: 7 + 0.5(pKa + log C) (textbook formula)."""
    t = lab.titrate({"volume_l": 0.1,
                     "contents": [{"species": "CH3COOH", "moles": 0.01}]},
                    {"species": "NaOH", "concentration_M": 1.0},
                    increments=22)
    near = min(t["curve"], key=lambda p: abs(p["volume_added_l"] - 0.01))
    c_anion = 0.01 / (0.1 + 0.01)
    expected = 7 + 0.5 * (4.74 + math.log10(c_anion))
    assert near["ph"] == pytest.approx(expected, abs=0.03)


def test_lab_api_state_and_error(client):
    r = client.post("/api/lab", json={"params": {
        "mode": "state", "volume_l": 1.0,
        "contents": [{"species": "HCl", "moles": 0.01},
                     {"species": "NaOH", "moles": 0.01}]}})
    assert r.status_code == 200
    assert r.get_json()["ph"]["ph"] == pytest.approx(7.0, abs=0.01)

    r = client.post("/api/lab", json={"params": {
        "mode": "state", "volume_l": 1.0,
        "contents": [{"species": "unknown_salt", "moles": 1.0}]}})
    assert r.status_code == 404
    assert r.get_json()["code"] == "UNKNOWN_SPECIES"


def test_lab_api_titration(client):
    r = client.post("/api/lab", json={"params": {
        "mode": "titrate", "volume_l": 0.1,
        "contents": [{"species": "CH3COOH", "moles": 0.01}],
        "titrant": {"species": "NaOH", "concentration_M": 1.0},
        "increments": 22}})
    assert r.status_code == 200
    body = r.get_json()
    assert len(body["curve"]) == 23
    assert body["equivalence_volume_l"] == pytest.approx(0.01, abs=1e-9)


def test_lab_api_species_listed(client):
    r = client.get("/api/lab/species")
    names = [s["species"] for s in r.get_json()["species"]]
    assert "HCl" in names and "CH3COOH" in names and "AgNO3" in names
