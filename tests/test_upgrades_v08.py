"""v0.8.0 engine upgrade & regression test suite.

Covers every numerical bug fix and new chemistry engine capability:
- Thermo: missing_dh guard, overflow-safe K, van 't Hoff T, atom balance
- Equilibrium: exact dilute Kw quadratic, >1M weak acid, exact common-ion Ksp
  for a>1 salts, reverse ICE (Q > K), polyprotic speciation, Nernst cell
- Lab: ascending-Ksp competing precipitation (AgI before AgCl)
- Kinetics: c0=0 order-2 guard, non-decaying fit guard, multi-point Arrhenius
- Stoichiometry: rational RREF balancer (neutral + redox + ionic), molar mass,
  limiting reagent & theoretical yield via /api/stoich
"""
import math
import pytest

from engine import equilibrium as eq
from engine import kinetics as kin
from engine import lab
from engine import stoich
from engine.thermo import ThermoData, _format_exp_scientific
from core.errors import ChemFluxError


# ------------------------------------------------------------------ thermo ---
def test_thermo_missing_dh_returns_none(tmp_path):
    csv_file = tmp_path / "t.csv"
    csv_file.write_text(
        "species,formula,phase,dHf_kJ_mol,dGf_kJ_mol,confidence,source\n"
        "A(g),A,gas,,-10.0,high,test\n"
        "B(g),B,gas,-20.0,-30.0,high,test\n",
        encoding="utf-8",
    )
    td = ThermoData(csv_file)
    res = td.reaction_energies("A(g) -> B(g)")
    assert res["dH_kJ_mol"] is None
    assert "A(g)" in res["missing_data"]


def test_thermo_large_ln_k_never_overflows():
    s = _format_exp_scientific(1500.0)
    assert "e+651" in s
    s_neg = _format_exp_scientific(-1500.0)
    assert "e-652" in s_neg


def test_thermo_vanthoff_and_balance_check(client):
    r = client.post("/api/thermo", json={
        "params": {"equation": "N2(g) + 3 H2(g) -> 2 NH3(g)", "temperature_K": 500.0}
    })
    assert r.status_code == 200
    body = r.get_json()
    assert body["balance"]["balanced"] is True
    assert body["temperature_K"] == 500.0
    assert body["dS_J_mol_K"] is not None and body["dS_J_mol_K"] < 0
    assert body["inversion_T_K"] is not None and 400 < body["inversion_T_K"] < 550
    assert body["dG_kJ_mol"] > 0  # Haber-Bosch becomes non-spontaneous at 500 K (std)
    assert body["spontaneous"] is False

    # Unbalanced equation is flagged honestly
    r_unbal = client.post("/api/thermo", json={
        "params": {"equation": "N2(g) + H2(g) -> NH3(g)"}
    })
    assert r_unbal.status_code == 200
    assert r_unbal.get_json()["balance"]["balanced"] is False


# ------------------------------------------------------------- equilibrium ---
def test_dilute_strong_acid_uses_exact_kw_quadratic():
    res = eq.acid_ph(1e-7, None)
    # Exact root of h^2 - 1e-7 h - 1e-14 = 0 is 1.618034e-7 -> pH = 6.791
    assert res["ph"] == pytest.approx(6.791, abs=0.002)


def test_dilute_strong_base_uses_exact_kw_quadratic():
    res = eq.strong_base_ph(1e-7)
    assert res["ph"] == pytest.approx(7.209, abs=0.002)


def test_concentrated_weak_acid_not_clamped_at_1M():
    res = eq.acid_ph(5.0, 0.0)  # Ka = 1, C = 5 M -> h^2 + h - 5 = 0 -> h = 1.791
    assert float(res["h_aq_M"]) == pytest.approx(1.791, rel=1e-2)


def test_ksp_common_ion_handles_a_greater_than_1():
    # Ag2SO4: a=2, b=1, Ksp = 1.7e-5. With [SO4^2-] = 0.1 M:
    # (2s)^2 * (0.1 + s) = 1.7e-5 -> s ~ sqrt(1.7e-5 / (4 * 0.1)) ~ 6.5e-3 M
    res = eq.ksp_solubility("Ag2SO4", 0.1)
    s = float(res["molar_solubility_M"])
    q = ((2 * s) ** 2) * (0.1 + s)
    assert q == pytest.approx(1.7e-5, rel=1e-3)


def test_ice_reverse_reaction_supported():
    # A(g) + B(g) -> 2 C(g), K = 4, starting with pure product C = 2 M -> Q = inf > K
    res = eq.ice_equilibrium("A(g) + B(g) -> 2 C(g)", 4.0,
                             {"A(g)": 0.0, "B(g)": 0.0, "C(g)": 2.0})
    assert res["direction"] == "reverse"
    fc = res["final_concentrations_M"]
    q_final = (fc["C(g)"] ** 2) / (fc["A(g)"] * fc["B(g)"])
    assert q_final == pytest.approx(4.0, rel=1e-3)


def test_polyprotic_phosphoric_acid_speciation(client):
    r = client.post("/api/equilibrium", json={
        "params": {"mode": "polyprotic", "concentration": 0.1,
                   "pkas": [2.12, 7.21, 12.32]}
    })
    assert r.status_code == 200
    body = r.get_json()
    # 0.1 M H3PO4 has pH ~ 1.62
    assert 1.55 < body["ph"] < 1.70
    assert pytest.approx(sum(body["fractions"].values()), abs=1e-3) == 1.0
    assert len(body["speciation_curves"]) == 4


def test_nernst_cell_potential(client):
    r = client.post("/api/equilibrium", json={
        "params": {"mode": "cell", "cathode": "Cu2+/Cu", "anode": "Zn2+/Zn",
                   "Q": 100.0, "temperature_K": 298.15}
    })
    assert r.status_code == 200
    body = r.get_json()
    # E = 1.10 - (0.05916/2)*log10(100) = 1.10 - 0.05916 ~ 1.0408 V
    assert body["E0_cell_V"] == pytest.approx(1.10, abs=0.01)
    assert body["E_cell_V"] == pytest.approx(body["E0_cell_V"] - 0.05916, abs=0.002)
    assert body["dG_kJ_mol"] < -190


# --------------------------------------------------------------------- lab ---
def test_competing_precipitation_prefers_least_soluble_salt():
    # Mix 0.01 mol Ag+, 0.01 mol Cl-, 0.01 mol I- in 1 L: AgI (Ksp 1.5e-16) MUST precipitate, not AgCl
    reg = lab.load_species()
    mix = lab.Mixture(volume_l=1.0, moles={"AgNO3": 0.01, "NaCl": 0.01, "KI": 0.01})
    state = lab.lab_state(mix, reg)
    precips = {p["precipitate"]: p["moles_precipitated"] for p in state["precipitates"]}
    assert "AgI" in precips
    assert precips["AgI"] == pytest.approx(0.01, abs=1e-5)
    assert precips.get("AgCl", 0.0) < 1e-6


# ---------------------------------------------------------------- kinetics ---
def test_kinetics_order2_zero_c0_does_not_crash():
    res = kin.concentration_at_time(2, 0.5, 0.0, 10.0)
    assert res["concentration_value"] == 0.0
    assert res["half_life"] == "inf"


def test_kinetics_fit_rejects_increasing_concentration():
    with pytest.raises(ChemFluxError) as exc:
        kin.fit_rate_law([0, 1, 2, 3], [1.0, 2.0, 3.0, 4.0])
    assert exc.value.code == "NO_PREDICTION"


def test_kinetics_fit_arrhenius(client):
    A_true, Ea_true = 1.0e12, 75.0
    ts = [290.0, 310.0, 330.0, 350.0]
    ks = [A_true * math.exp(-Ea_true * 1000.0 / (8.314462618 * t)) for t in ts]
    r = client.post("/api/kinetics", json={
        "params": {"mode": "fit_arrhenius", "temperatures_K": ts, "rate_constants": ks}
    })
    assert r.status_code == 200
    body = r.get_json()
    assert body["Ea_kJ_mol"] == pytest.approx(Ea_true, rel=1e-3)
    assert body["r2"] == pytest.approx(1.0, abs=1e-5)


# ----------------------------------------------------------- stoichiometry ---
def test_stoich_balance_redox_and_ionic(client):
    r1 = client.post("/api/stoich", json={
        "params": {"mode": "balance",
                   "equation": "KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2"}
    })
    assert r1.status_code == 200
    b1 = r1.get_json()
    assert b1["reactants"] == {"KMnO4": 2, "HCl": 16}
    assert b1["products"] == {"KCl": 2, "MnCl2": 2, "H2O": 8, "Cl2": 5}

    r2 = client.post("/api/stoich", json={
        "params": {"mode": "balance",
                   "equation": "MnO4- + Fe2+ + H+ -> Mn2+ + Fe3+ + H2O"}
    })
    assert r2.status_code == 200
    b2 = r2.get_json()
    assert b2["charge_conserved"] is True
    assert b2["reactants"] == {"MnO4-": 1, "Fe2+": 5, "H+": 8}
    assert b2["products"] == {"Mn2+": 1, "Fe3+": 5, "H2O": 4}


def test_stoich_molar_mass_hydrate_and_limiting(client):
    r_mm = client.post("/api/stoich", json={
        "params": {"mode": "molar_mass", "formula": "CuSO4.5H2O"}
    })
    assert r_mm.status_code == 200
    assert r_mm.get_json()["molar_mass_g_mol"] == pytest.approx(249.68, abs=0.05)

    r_lim = client.post("/api/stoich", json={
        "params": {
            "mode": "limiting",
            "equation": "Fe + O2 -> Fe2O3",
            "amounts_g": {"Fe": 10.0, "O2": 10.0},
        }
    })
    assert r_lim.status_code == 200
    b = r_lim.get_json()
    assert b["limiting_reagent"] == "Fe"
    fe2o3 = b["products"][0]
    assert fe2o3["theoretical_g"] == pytest.approx(14.297, abs=0.05)
