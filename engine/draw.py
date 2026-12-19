"""2D skeletal drawings (RDKit) so the UI shows structures instead of SMILES text."""
from rdkit import Chem
from rdkit.Chem import rdDepictor
from rdkit.Chem.Draw import rdMolDraw2D
from rdkit.Chem.rdMolDescriptors import CalcMolFormula


def structure(mol_or_smiles) -> dict:
    """Return {svg, formula}; empty strings if the molecule cannot be read."""
    mol = (Chem.MolFromSmiles(mol_or_smiles) if isinstance(mol_or_smiles, str)
           else Chem.Mol(mol_or_smiles))
    if mol is None:
        return {"svg": "", "formula": ""}
    rdDepictor.SetPreferCoordGen(True)
    rdDepictor.Compute2DCoords(mol)
    drawer = rdMolDraw2D.MolDraw2DSVG(-1, -1)   # canvas sized to the molecule
    options = drawer.drawOptions()
    options.clearBackground = False
    options.fixedBondLength = 40
    options.bondLineWidth = 1.6
    options.padding = 0.08
    if mol.GetNumHeavyAtoms() <= 4:   # a bare line is unreadable: write CH3, CH2 with generous bond length
        options.fixedBondLength = 96
        options.fixedFontSize = 14
        options.padding = 0.14
        for atom in mol.GetAtoms():
            if atom.GetSymbol() == "C" and not atom.GetFormalCharge():
                h = atom.GetTotalNumHs()
                tail = "" if not h else "H" if h == 1 else f"H<sub>{h}</sub>"
                options.atomLabels[atom.GetIdx()] = "C" + tail
    rdMolDraw2D.PrepareAndDrawMolecule(drawer, mol)
    drawer.FinishDrawing()
    svg = drawer.GetDrawingText()
    return {"svg": svg[svg.index("<svg"):], "formula": CalcMolFormula(mol)}
