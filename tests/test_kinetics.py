"""P6 kinetics tests: all values derive from math on synthetic data.

Synthetic data is generated in-test from known equations (labelled), then the
fitting must recover the parameters — a round-trip identity, not an invented
chemical datum.
"""
import math

import pytest

from engine import kinetics as kin


def test_arrhenius_identity():
    k = kin.arrhenius_rate_constant(1e13, 50.0, 298.0)["k_value"]
    expected = 1e13 * math.exp(-50000 / (8.314462618 * 298.0))
    assert k == pytest.approx(expected, rel=1e-9)


def test_arrhenius_temperature_sensitivity():
    """Same Ea: higher T always gives larger k (monotonic identity)."""
    k1 = kin.arrhenius_rate_constant(1e13, 50.0, 298.0)["k_value"]
    k2 = kin.arrhenius_rate_constant(1e13, 50.0, 308.0)["k_value"]
    assert k2 > k1


def test_activation_energy_two_point_roundtrip():
    """Generate k1, k2 from a known Ea; the two-point form must recover it."""
    ea_true = 75.0  # kJ/mol
    a = 5e12
    t1, t2 = 300.0, 350.0
    k1 = a * math.exp(-ea_true * 1000 / (8.314462618 * t1))
    k2 = a * math.exp(-ea_true * 1000 / (8.314462618 * t2))
    result = kin.activation_energy(k1, t1, k2, t2)
    assert result["Ea_kJ_mol"] == pytest.approx(ea_true, rel=1e-6)


def test_first_order_integrated_law():
    """First order, k=2e-3, c0=1.0: at t=100 s, [A] = c0 e^-0.2 (closed form)."""
    r = kin.concentration_at_time(1, 2e-3, 1.0, 100.0)
    assert r["concentration_value"] == pytest.approx(1.0 * math.exp(-0.2), rel=1e-9)
    assert r["half_life_value"] == pytest.approx(math.log(2) / 2e-3, rel=1e-9)


def test_second_order_half_life_identity():
    """Second order t_half = 1/(k c0): concentration halves exactly at t_half."""
    k, c0 = 0.5, 2.0
    t_half = 1.0 / (k * c0)
    r = kin.concentration_at_time(2, k, c0, t_half)
    assert r["concentration_value"] == pytest.approx(c0 / 2, rel=1e-9)


def test_zero_order_linear():
    r = kin.concentration_at_time(0, 1e-4, 0.01, 50.0)
    assert r["concentration_value"] == pytest.approx(0.01 - 1e-4 * 50, rel=1e-9)


def test_fit_recovers_first_order():
    """Synthetic first-order series (k = 3e-4, labelled): fit must recover
    order 1 and k within 2%."""
    k_true, c0 = 3e-4, 1.0
    times = [0, 100, 200, 400, 800, 1600]
    conc = [c0 * math.exp(-k_true * t) for t in times]
    result = kin.fit_rate_law(times, conc)
    assert result["best_order"] == 1
    assert float(result["k"]) == pytest.approx(k_true, rel=0.02)
    assert result["r2"] > 0.999


def test_fit_recovers_second_order():
    k_true, c0 = 0.05, 1.0
    times = [0, 10, 20, 40, 80, 160]
    conc = [c0 / (1 + k_true * c0 * t) for t in times]
    result = kin.fit_rate_law(times, conc)
    assert result["best_order"] == 2
    assert float(result["k"]) == pytest.approx(k_true, rel=0.02)


def test_fit_reports_all_orders_and_source():
    k_true = 1e-3
    times = [0, 100, 300, 700, 1500]
    conc = [1.0 * math.exp(-k_true * t) for t in times]
    result = kin.fit_rate_law(times, conc)
    assert set(result["all_orders"]) == {"0", "1", "2"}
    assert "user-supplied" in result["source"]


def test_fit_rejects_bad_data():
    from core.errors import ChemFluxError
    with pytest.raises(ChemFluxError):
        kin.fit_rate_law([0, 1, 2], [1.0])           # length mismatch
    with pytest.raises(ChemFluxError):
        kin.fit_rate_law([1, 1, 1], [1.0, 0.9, 0.8])  # identical times
    with pytest.raises(ChemFluxError):
        kin.fit_rate_law([0, 1, 2], [1.0, 0.0, -1.0])  # non-positive conc


def test_kinetics_api(client):
    r = client.post("/api/kinetics", json={"params": {
        "mode": "fit",
        "times": [0, 100, 200, 400],
        "concentrations": [1.0, math.exp(-0.02), math.exp(-0.04),
                           math.exp(-0.08)]}})
    body = r.get_json()
    assert body["best_order"] == 1
    assert body["r2"] > 0.99

    r = client.post("/api/kinetics", json={"params": {"mode": "nope"}})
    assert r.status_code == 400
    assert r.get_json()["code"] == "INVALID_INPUT"
