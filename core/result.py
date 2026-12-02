"""Result envelope: every quantitative answer carries value, units, method,
source and confidence, per the product contract."""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Result:
    value: Any
    units: str
    method: str
    source: str
    confidence: str = "high"
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "value": self.value,
            "units": self.units,
            "method": self.method,
            "source": self.source,
            "confidence": self.confidence,
            **({"notes": self.notes} if self.notes else {}),
        }


def no_prediction(reason: str, hint: str = "") -> dict:
    """The honest 'we cannot answer' envelope."""
    out = {"prediction": "no prediction", "reason": reason}
    if hint:
        out["hint"] = hint
    return out
