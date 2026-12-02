"""Regressions found by looking at the UI. Expected values are identities."""
import pytest

from engine.kinetics import fit_rate_law
from engine.lab import Mixture, lab_state, load_species


def conc(contents, volume=1.0):
    s = lab_state(Mixture(volume, dict(contents)), load_species())
    return s, {k: float(v) for k, v in s["ions_M"].items()}


@pytest.mark.parametrize("contents", [
    [("HCl", 0.01), ("NaOH", 0.005)],
    [("CH3COOH", 0.1)],
    [("CH3COOH", 0.1), ("NaOH", 0.05)],
    [("CH3COONa", 0.1)],
    [("NaOH", 0.02), ("MgCl2", 0.005)],
])
def test_water_equilibrium_and_ph_agree(contents):
    s, c = conc(contents)
    assert c["H+(aq)"] * c["OH-(aq)"] == pytest.approx(1e-14, rel=1e-3)
    assert s["ph"]["ph"] == pytest.approx(-__import__("math").log10(c["H+(aq)"]), abs=1e-3)


def test_excess_strong_acid_concentrations():
    _, c = conc([("HCl", 0.01), ("NaOH", 0.005)])
    assert c["H+(aq)"] == pytest.approx(0.005, rel=1e-4)


def test_weak_acid_is_only_partly_dissociated():
    _, c = conc([("CH3COOH", 0.1)])
    assert c["CH3COO-(aq)"] == pytest.approx(c["H+(aq)"], rel=1e-3)
    assert c["CH3COOH(aq)"] + c["CH3COO-(aq)"] == pytest.approx(0.1, rel=1e-4)


def test_zero_order_rate_constant_from_straight_line():
    """[A] = 1.0 - 0.001 t exactly -> k = 0.001, best order 0."""
    r = fit_rate_law([0, 100, 200, 400], [1.0, 0.9, 0.8, 0.6])
    assert r["best_order"] == 0
    assert float(r["all_orders"]["0"]["k"]) == pytest.approx(0.001, rel=1e-6)
