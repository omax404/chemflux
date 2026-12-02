"""Molecule input model: accepts SMILES, MDL MOL block or InChI, validates."""
from dataclasses import dataclass

from rdkit import Chem
from rdkit import RDLogger

from .errors import ChemFluxError, invalid_smiles

RDLogger.DisableLog("rdApp.warning")

SUPPORTED_FORMATS = ("smiles", "molfile", "inchi")

# Guard rails: absurdly large inputs can destabilise the RDKit parser
# (observed: segfault on very long SMILES), so reject them before parsing.
MAX_LENGTHS = {"smiles": 5000, "inchi": 5000, "molfile": 200000}


def _parse_one(value: str, fmt: str):
    if fmt == "smiles":
        return Chem.MolFromSmiles(value)
    if fmt == "molfile":
        return Chem.MolFromMolBlock(value)
    if fmt == "inchi":
        return Chem.MolFromInchi(value)
    raise ChemFluxError(
        f"unsupported input format {fmt!r}", "UNSUPPORTED_INPUT",
        f"Supported formats: {', '.join(SUPPORTED_FORMATS)}",
    )


@dataclass
class MolInput:
    """A validated molecule coming from an API request."""

    format: str
    raw: str
    mol: Chem.Mol
    canonical_smiles: str

    @classmethod
    def from_request(cls, body: dict) -> "MolInput":
        """Extract the structure from a request body.

        Accepts both the Phase-1 envelope ``{"input": {"smiles": ...}}`` and the
        legacy flat contract ``{"smiles": ...}``.
        """
        if not isinstance(body, dict):
            raise ChemFluxError(
                "request body must be a JSON object", "INVALID_INPUT",
                'Send e.g. {"input": {"smiles": "CCO"}}',
            )
        structure = body.get("input", body)
        if not isinstance(structure, dict):
            structure = {}
        for fmt in SUPPORTED_FORMATS:
            value = structure.get(fmt)
            if value:
                if not isinstance(value, str):
                    raise ChemFluxError(
                        f"field {fmt!r} must be a string", "INVALID_INPUT",
                        f"Send the {fmt} as a single JSON string.",
                    )
                if len(value) > MAX_LENGTHS[fmt]:
                    raise ChemFluxError(
                        f"{fmt} input too large ({len(value)} chars, "
                        f"max {MAX_LENGTHS[fmt]})", "INVALID_INPUT",
                        "Split very large structures or reduce the input size.",
                    )
                return cls._build(value, fmt)
        raise ChemFluxError(
            "no structure provided", "INVALID_INPUT",
            'Provide one of the fields: "smiles", "molfile" or "inchi", e.g. '
            '{"input": {"smiles": "CCO"}}',
        )

    @classmethod
    def _build(cls, value: str, fmt: str) -> "MolInput":
        try:
            mol = _parse_one(value, fmt)
        except ChemFluxError:
            raise
        except Exception as exc:  # RDKit can raise its own exception types
            raise invalid_smiles(value) from exc
        if mol is None:
            raise invalid_smiles(value)
        try:
            Chem.SanitizeMol(mol)
        except Exception as exc:
            raise invalid_smiles(value) from exc
        return cls(
            format=fmt,
            raw=value,
            mol=mol,
            canonical_smiles=Chem.MolToSmiles(mol),
        )
