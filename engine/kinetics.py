"""Kinetics engine: Arrhenius, integrated rate laws, order/k & Arrhenius fitting.

No built-in rate data: every numeric result derives from user-supplied inputs
via closed-form kinetics (math identities) or linear regression on the user's
own time series. Confidence is high for the math, and fits report R^2.
"""
import math

from core.errors import ChemFluxError

R_GAS = 8.314462618


def arrhenius_rate_constant(a_factor: float, ea_kj_mol: float,
                            temperature_k: float) -> dict:
    if a_factor <= 0 or temperature_k <= 0:
        raise ChemFluxError(
            "A and T must be positive", "INVALID_INPUT",
            "The pre-exponential factor and temperature are physical "
            "quantities and must be > 0.")
    k = a_factor * math.exp(-ea_kj_mol * 1000.0 / (R_GAS * temperature_k))
    return {
        "k": f"{k:.4e}",
        "k_value": k,
        "units": f"depends on reaction order (per {a_factor:.1e} A units)",
        "method": "Arrhenius: k = A exp(-Ea/(R T))",
        "params": {"A": a_factor, "Ea_kJ_mol": ea_kj_mol,
                   "T_K": temperature_k},
        "confidence": "high",
        "source": "mathematical identity (Arrhenius equation)",
    }


def activation_energy(k1: float, t1: float, k2: float,
                      t2: float) -> dict:
    """Ea from two rate constants at two temperatures (Arrhenius identity):
    Ea = R ln(k2/k1) / (1/T1 - 1/T2)."""
    if k1 <= 0 or k2 <= 0 or t1 <= 0 or t2 <= 0:
        raise ChemFluxError("k and T values must be positive", "INVALID_INPUT",
                            "Rate constants and temperatures must be > 0.")
    if t1 == t2:
        raise ChemFluxError("temperatures must differ", "INVALID_INPUT",
                            "Provide two distinct temperatures.")
    ea = R_GAS * math.log(k2 / k1) / (1.0 / t1 - 1.0 / t2)
    return {
        "Ea_kJ_mol": round(ea / 1000.0, 4),
        "method": "Arrhenius two-point form: Ea = R ln(k2/k1)/(1/T1 - 1/T2)",
        "confidence": "high",
        "source": "mathematical identity (Arrhenius equation)",
    }


def concentration_at_time(order: int, k: float, c0: float,
                           t: float) -> dict:
    """Integrated rate laws for order 0, 1, 2 (closed form)."""
    checks = {"order": order in (0, 1, 2), "k": k > 0, "c0": c0 >= 0,
              "t": t >= 0}
    if not all(checks.values()):
        raise ChemFluxError(
            f"invalid input: {checks}", "INVALID_INPUT",
            "order must be 0, 1 or 2; k > 0; c0 >= 0; t >= 0.",
        )
    if order == 0:
        c = max(c0 - k * t, 0.0)
        half_life: float | None = c0 / (2 * k)
        formula = "[A] = [A]0 - k t"
    elif order == 1:
        c = c0 * math.exp(-k * t)
        half_life = math.log(2) / k
        formula = "ln[A] = ln[A]0 - k t"
    else:
        c = c0 / (1 + k * c0 * t) if (1 + k * c0 * t) > 0 else 0.0
        half_life = (1.0 / (k * c0)) if c0 > 0 else None
        formula = "1/[A] = 1/[A]0 + k t"
    return {
        "concentration": f"{c:.6e}",
        "concentration_value": c,
        "half_life": f"{half_life:.4e}" if half_life is not None else "inf",
        "half_life_value": half_life,
        "order": order,
        "k": k,
        "formula": formula,
        "method": "integrated rate law (closed form)",
        "confidence": "high",
        "source": "mathematical identity (textbook integrated rate laws)",
    }


def _linear_regression(xs: list[float], ys: list[float]) -> tuple[float, float, float]:
    """Return (slope, intercept, r_squared)."""
    n = len(xs)
    if n < 3:
        raise ChemFluxError(
            "need at least 3 data points to fit", "INVALID_INPUT",
            "Provide at least 3 data points.")
    mx = sum(xs) / n
    my = sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        raise ChemFluxError("x values must vary", "INVALID_INPUT",
                            "All independent-variable points are identical.")
    slope = sxy / sxx
    intercept = my - slope * mx
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    ss_tot = sum((y - my) ** 2 for y in ys)
    r2 = 1.0 - ss_res / ss_tot if ss_tot else 0.0
    return slope, intercept, r2


def fit_rate_law(times: list[float], concentrations: list[float]) -> dict:
    """Fit order 0/1/2 to (t, [A]) data; pick the best R^2 with positive k."""
    if len(times) != len(concentrations):
        raise ChemFluxError(
            "times and concentrations must have equal length", "INVALID_INPUT",
            "Provide paired (t, [A]) data points.")
    if any(c < 0 for c in concentrations) or any(t < 0 for t in times):
        raise ChemFluxError("negative values in data", "INVALID_INPUT",
                            "Times and concentrations must be >= 0.")
    if any(c <= 0 for c in concentrations):
        raise ChemFluxError(
            "zero or negative concentration in data", "INVALID_INPUT",
            "Order-1 and order-2 analysis need positive concentrations "
            "(log/1/[A] transforms).",
        )
    pairs = sorted(zip(times, concentrations))
    ts = [p[0] for p in pairs]
    cs = [p[1] for p in pairs]
    fits = {}
    slope0, _, r2_0 = _linear_regression(ts, cs)  # [A] vs t
    fits["0"] = {"k": max(-slope0, 0.0), "r2": r2_0 if slope0 < 0 else 0.0}
    slope1, _, r2_1 = _linear_regression(ts, [math.log(c) for c in cs])
    fits["1"] = {"k": max(-slope1, 0.0), "r2": r2_1 if slope1 < 0 else 0.0}
    slope2, _, r2_2 = _linear_regression(ts, [1.0 / c for c in cs])
    fits["2"] = {"k": max(slope2, 0.0), "r2": r2_2 if slope2 > 0 else 0.0}

    valid = {o: v for o, v in fits.items() if v["k"] > 0}
    if not valid:
        raise ChemFluxError(
            "concentration does not decrease over time", "NO_PREDICTION",
            "Rate-law decay fitting requires [A] to decrease as time increases.",
        )
    best = max(valid, key=lambda o: valid[o]["r2"])
    order = int(best)
    return {
        "best_order": order,
        "k": f"{fits[best]['k']:.4e}",
        "r2": round(fits[best]["r2"], 5),
        "all_orders": {o: {"k": f"{v['k']:.4e}", "r2": round(v["r2"], 5)}
                       for o, v in fits.items()},
        "half_life": concentration_at_time(order, fits[best]["k"],
                                           cs[0], 0.0)["half_life"],
        "n_points": len(ts),
        "method": "linear regression of [A], ln[A] and 1/[A] vs t; best R^2 with k > 0 wins",
        "confidence": "high",
        "source": "fit to user-supplied data (no built-in rate data)",
    }


def fit_arrhenius(temperatures_k: list[float],
                  rate_constants: list[float]) -> dict:
    """Multi-point Arrhenius fit: ln(k) = ln(A) - (Ea / R) * (1 / T)."""
    if len(temperatures_k) != len(rate_constants):
        raise ChemFluxError(
            "temperatures and rate_constants must have equal length",
            "INVALID_INPUT", "Provide paired (T_K, k) measurements.")
    if any(t <= 0 for t in temperatures_k) or any(k <= 0 for k in rate_constants):
        raise ChemFluxError("T and k must all be positive", "INVALID_INPUT",
                            "Provide temperatures in K > 0 and k > 0.")
    inv_t = [1.0 / t for t in temperatures_k]
    ln_k = [math.log(k) for k in rate_constants]
    slope, intercept, r2 = _linear_regression(inv_t, ln_k)
    ea_kj = -slope * R_GAS / 1000.0
    a_factor = math.exp(intercept) if abs(intercept) < 700 else math.inf
    return {
        "Ea_kJ_mol": round(ea_kj, 4),
        "A": f"{a_factor:.4e}" if math.isfinite(a_factor) else f"exp({intercept:.2f})",
        "ln_A": round(intercept, 4),
        "r2": round(r2, 5),
        "n_points": len(temperatures_k),
        "method": "linear regression of ln(k) vs 1/T (Arrhenius plot)",
        "confidence": "high",
        "source": "fit to user-supplied (T, k) data",
    }
