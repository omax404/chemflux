"""P3 equilibrium tests: pH, buffers, Ksp, ICE, cell potentials.

Constants used in assertions (pKa, Ksp, E) come from sourced CSV rows
transcribed from named tables this build; solver results are additionally
cross-checked against closed-form analytics (math identities).
"""
import math

import pytest

from engine import equilibrium as eq


# ------------------------------------------------------------------- pH ----
def test_strong_acid_ph():
    assert eq.acid_ph(0.01, None)["ph"] == pytest.approx(2.0, abs=0.01)


def test_strong_acid_dilute_ph_tends_to_7():
    assert eq.acid_ph(1e-8, None)["ph"] == pytest.approx(6.98, abs=0.05)


def test_weak_acid_ph_exact_solver():
    """0.1 M acetic acid, pKa 4.74 (GWU table, sourced).
    Closed form: h = (sqrt(Ka^2 + 4 Ka C) - Ka)/2 -> pH 2.8735."""
    ka = 10 ** (-4.74)
    c = 0.1
    h_analytic = (math.sqrt(ka * ka + 4 * ka * c) - ka) / 2
    expected = -math.log10(h_analytic)
    assert eq.acid_ph(c, 4.74)["ph"] == pytest.approx(expected, abs=0.005)


def test_strong_base_ph():
    assert eq.strong_base_ph(0.01)["ph"] == pytest.approx(12.0, abs=0.01)


def test_pure_water_neutral():
    assert eq.acid_ph(0.0, None)["ph"] == pytest.approx(7.0, abs=0.01)


def test_buffer_henderson_hasselbalch():
    assert eq.buffer_ph(0.1, 0.1, 4.74)["ph"] == pytest.approx(4.74, abs=0.01)
    assert eq.buffer_ph(0.01, 0.1, 4.74)["ph"] == pytest.approx(5.74, abs=0.01)


def test_buffer_rejects_zero_concentration():
    from core.errors import ChemFluxError
    with pytest.raises(ChemFluxError):
        eq.buffer_ph(0.0, 0.1, 4.74)


# ------------------------------------------------------------------ Ksp ----
def test_agcl_solubility_closed_form():
    """AgCl Ksp 1.8e-10 (UMass table, sourced): s = sqrt(Ksp) = 1.342e-5 M."""
    r = eq.ksp_solubility("AgCl")
    assert float(r["molar_solubility_M"]) == pytest.approx(
        math.sqrt(1.8e-10), rel=0.02)


def test_pbcl2_solubility_stoich_ab2():
    """PbCl2 Ksp 1.7e-5: s = (Ksp/4)^(1/3) = 1.62e-2 M."""
    r = eq.ksp_solubility("PbCl2")
    assert float(r["molar_solubility_M"]) == pytest.approx(
        (1.7e-5 / 4) ** (1 / 3), rel=0.02)


def test_common_ion_effect():
    """AgCl in 0.1 M Cl-: s = Ksp/0.1 = 1.8e-9 M (textbook common-ion)."""
    r = eq.ksp_solubility("AgCl", common_ion_conc=0.1)
    assert float(r["molar_solubility_M"]) == pytest.approx(1.8e-9, rel=0.05)


def test_unknown_compound_structured():
    from core.errors import ChemFluxError
    with pytest.raises(ChemFluxError) as err:
        eq.ksp_solubility("AgNO3")
    assert err.value.code == "UNKNOWN_SPECIES"


# ------------------------------------------------------------------ ICE ----
def test_ice_closed_form_ab2c():
    """A + B -> 2C, K=64, initial 1/1/0: analytic x = 1.6 -> C=1.6, A=B=0.2."""
    r = eq.ice_equilibrium("A(g) + B(g) -> 2 C(g)", 64.0,
                           {"A(g)": 1.0, "B(g)": 1.0, "C(g)": 0.0})
    assert float(r["extent"]) == pytest.approx(1.6, abs=1e-3)
    c = r["final_concentrations_M"]
    assert c["C(g)"] == pytest.approx(1.6, abs=1e-2)
    assert c["A(g)"] == pytest.approx(0.2, abs=1e-2)
    q = c["C(g)"] ** 2 / (c["A(g)"] * c["B(g)"])
    assert q == pytest.approx(64.0, rel=0.01)


def test_ice_haber_high_conversation():
    """N2 + 3 H2 -> 2 NH3 with K from the sourced dGf (-32.8 kJ/mol):
    the solver must return concentrations whose Q equals K."""
    K = math.exp(32.8e3 / (8.314462618 * 298.15))
    r = eq.ice_equilibrium("N2(g) + 3 H2(g) -> 2 NH3(g)", K,
                           {"N2(g)": 1.0, "H2(g)": 3.0, "NH3(g)": 0.0})
    c = r["final_concentrations_M"]
    q = c["NH3(g)"] ** 2 / (c["N2(g)"] * c["H2(g)"] ** 3)
    assert q == pytest.approx(K, rel=0.01)


def test_ice_rejects_missing_initial():
    from core.errors import ChemFluxError
    with pytest.raises(ChemFluxError):
        eq.ice_equilibrium("A(g) -> B(g)", 1.0, {"A(g)": 1.0})


# ----------------------------------------------------------------- cell ----
def test_daniell_cell():
    """Cu2+/Cu - Zn2+/Zn = 0.337 - (-0.7618) = 1.0988 V.
    Published textbook value: 1.10 V."""
    r = eq.cell_potential("Cu2+/Cu", "Zn2+/Zn")
    assert r["E_cell_V"] == pytest.approx(1.0988, abs=1e-4)
    assert abs(r["E_cell_V"] - 1.10) < 0.02


def test_zn_mg_cell():
    r = eq.cell_potential("Zn2+/Zn", "Mg2+/Mg")
    assert r["E_cell_V"] == pytest.approx(-0.7618 - (-2.372), abs=1e-4)


def test_cell_unknown_couple_structured():
    from core.errors import ChemFluxError
    with pytest.raises(ChemFluxError) as err:
        eq.cell_potential("Cu2+/Cu", "Xx2+/Xx")
    assert err.value.code == "UNKNOWN_SPECIES"


def test_data_couple_rows_all_have_sources():
    from pathlib import Path
    import csv
    for name in ("potentials.csv", "pka.csv", "solubility.csv"):
        with open(Path(__file__).resolve().parent.parent / "data" / name,
                  encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                assert row["source"].strip(), f"{name} row missing source"


# ------------------------------------------------------------------- API ---
def test_equilibrium_api_ph(client):
    r = client.post("/api/equilibrium",
                    json={"params": {"mode": "ph", "concentration": 0.1,
                                     "pka": 4.74}})
    assert r.status_code == 200
    body = r.get_json()
    assert body["ph"] == pytest.approx(2.873, abs=0.01)
    assert body["source"] and body["confidence"]


def test_equilibrium_api_ksp(client):
    r = client.post("/api/equilibrium",
                    json={"params": {"mode": "ksp", "compound": "BaSO4"}})
    body = r.get_json()
    assert float(body["molar_solubility_M"]) == pytest.approx(
        math.sqrt(1.1e-10), rel=0.02)


def test_equilibrium_api_unknown_mode(client):
    r = client.post("/api/equilibrium", json={"params": {"mode": "magic"}})
    assert r.status_code == 400
    assert r.get_json()["code"] == "INVALID_INPUT"
