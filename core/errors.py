"""Structured errors: every API failure returns {error, code, hint}."""

CODES = {
    "INVALID_SMILES": 400,
    "INVALID_MOLFILE": 400,
    "INVALID_INPUT": 400,
    "UNSUPPORTED_INPUT": 400,
    "NO_PREDICTION": 200,
    "NO_CONFORMER": 422,
    "UNKNOWN_SPECIES": 404,
    "NOT_FOUND": 404,
    "METHOD_NOT_ALLOWED": 405,
    "INTERNAL": 500,
}


class ChemFluxError(Exception):
    """An error that is reported to the API client in structured form."""

    def __init__(self, message: str, code: str, hint: str, status: int | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.hint = hint
        self.status = status if status is not None else CODES.get(code, 500)

    def payload(self) -> dict:
        return {"error": self.message, "code": self.code, "hint": self.hint}


def invalid_smiles(raw: str) -> ChemFluxError:
    shown = raw if len(raw) <= 80 else raw[:80] + "..."
    return ChemFluxError(
        f"could not parse structure input: {shown!r}",
        "INVALID_SMILES",
        "Provide a valid SMILES string, MDL MOL block, or InChI. "
        "Check for unbalanced brackets or invalid atom symbols.",
    )
