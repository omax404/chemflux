"""P3 thermodynamics tests.

Every asserted value is either (a) Hess's-law arithmetic over dHf/dGf values
fetched and transcribed with sources in data/thermo.csv, or (b) a mathematical
identity (K = exp(-dG/RT), dH sums). Published check values are noted in
comments with generous tolerances and are NOT the test's basis — the sourced
transcription is.
"""
import math

import pytest

from engine.thermo import ThermoData


@pytest.fixture(scope="module")
def thermo():
    return ThermoData()


def test_thermo_rows_have_sources():
    from pathlib import Path
    import csv
    with open(Path(__file__).resolve().parent.parent / "data" / "thermo.csv",
              encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            assert row["source"].strip()
            if row["species"] not in ("CH4(g)",):  # blank dGf is deliberate
                assert row["dHf_kJ_mol"].strip(), row["species"]


def test_methane_combustion_dH(thermo):
    """CH4 + 2 O2 -> CO2 + 2 H2O(l): Hess from sourced dHf values.

    Published check: -890.4 kJ/mol (NIST WebBook) — tolerance covers
    transcription rounding (-74.9 for CH4, -285.8 for H2O(l)).
    """
    r = thermo.reaction_energies("CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)")
    assert r["dH_kJ_mol"] == pytest.approx(-890.2, abs=2.0)
    assert r["confidence"] == "high"


def test_water_formation_dH(thermo):
    r = thermo.reaction_energies("H2(g) + 0.5 O2(g) -> H2O(l)")
    assert r["dH_kJ_mol"] == pytest.approx(-285.8, abs=0.2)


def test_haber_thermodynamics_and_K(thermo):
    """N2 + 3 H2 -> 2 NH3. Published check: K(298 K) ~ 6e5 (Atkins)."""
    r = thermo.reaction_energies("N2(g) + 3 H2(g) -> 2 NH3(g)")
    assert r["dH_kJ_mol"] == pytest.approx(-92.2, abs=0.5)
    assert r["dG_kJ_mol"] == pytest.approx(-32.8, abs=0.5)
    ln_k = -r["dG_kJ_mol"] * 1000 / (8.314462618 * 298.15)
    assert r["equilibrium"]["ln_K"] == pytest.approx(ln_k, abs=0.1)
    K = float(r["equilibrium"]["K_298K"])
    assert 1e5 < K < 1e6, "order-of-magnitude agreement with published K"


def test_hcl_formation_dH(thermo):
    r = thermo.reaction_energies("0.5 H2(g) + 0.5 Cl2(g) -> HCl(g)")
    assert r["dH_kJ_mol"] == pytest.approx(-92.30, abs=0.1)


def test_co_oxidation_gibbs_identity(thermo):
    """CO + 0.5 O2 -> CO2: identity K = exp(-dG/RT)."""
    r = thermo.reaction_energies("CO(g) + 0.5 O2(g) -> CO2(g)")
    expected_ln_k = r["dG_kJ_mol"] * 1000 / (8.314462618 * 298.15)
    assert r["equilibrium"]["ln_K"] == pytest.approx(-expected_ln_k, abs=0.05)
    assert float(r["equilibrium"]["K_298K"]) > 1e40  # enormous, as published


def test_missing_dGf_returns_no_prediction(thermo):
    """CH4(g) has no transcribed dGf — the engine must refuse, not guess."""
    r = thermo.reaction_energies("CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)")
    assert r["dG_kJ_mol"] is None
    assert r["equilibrium"]["prediction"] == "no prediction"
    assert "CH4(g)" in r["equilibrium"]["reason"]


def test_unknown_species_is_structured_error(thermo):
    from core.errors import ChemFluxError
    with pytest.raises(ChemFluxError) as err:
        thermo.reaction_energies("Zz(g) -> H2O(l)")
    assert err.value.code == "UNKNOWN_SPECIES"


def test_equation_without_arrow_is_invalid(thermo):
    from core.errors import ChemFluxError
    with pytest.raises(ChemFluxError) as err:
        thermo.reaction_energies("CH4(g) + O2(g)")
    assert err.value.code == "INVALID_INPUT"


def test_element_reference_states_are_zero(thermo):
    for sp in ("O2(g)", "N2(g)", "H2(g)", "Cl2(g)"):
        assert thermo.species[sp].dHf == 0.0
        assert thermo.species[sp].dGf == 0.0


def test_thermo_api_endpoint(client):
    r = client.post("/api/thermo",
                    json={"params": {"equation":
                                     "CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)"}})
    assert r.status_code == 200
    body = r.get_json()
    assert body["dH_kJ_mol"] == pytest.approx(-890.2, abs=2.0)
    for key in ("value", "units", "method", "source", "confidence"):
        assert key in body["envelope"]
