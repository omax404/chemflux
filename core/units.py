"""Physical constants and small unit helpers used by plugins."""
from dataclasses import dataclass

R_GAS = 8.314462618  # J/(mol K), CODATA 2018, https://physics.nist.gov/cuu/Constants/
R_KCAL = R_GAS / 4184.0  # kcal/(mol K)
ATM = 101325.0  # Pa

KCAL_PER_KJ = 1.0 / 4.184
KJ_PER_KCAL = 4.184


@dataclass
class Quantity:
    value: float
    units: str

    def in_units(self, target: str) -> float:
        if self.units == target:
            return self.value
        if self.units == "kJ/mol" and target == "kcal/mol":
            return self.value * KCAL_PER_KJ
        if self.units == "kcal/mol" and target == "kJ/mol":
            return self.value * KJ_PER_KCAL
        raise ValueError(f"cannot convert {self.units} to {target}")
