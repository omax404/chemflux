"""Hückel Molecular Orbital (HMO) & pi-conjugation engine (zero external numeric deps).

Extracts the largest pi-conjugated sp2/sp subgraph from an RDKit molecule, constructs the
Streitwieser (1961) heteroatom-parameterized Hückel Hamiltonian H_ii = alpha + h_X*beta,
H_ij = k_XY*beta, diagonalizes it exactly via cyclic Jacobi rotations (tol 1e-12), and
computes MO energies, HOMO/LUMO gap, UV-Vis lambda_max estimate, Hückel 4n+2 aromaticity,
delocalization energy, Coulson pi-bond orders, and pi-electron densities.
"""
import math
from collections import deque

from core.result import no_prediction

# Streitwieser (1961) Molecular Orbital Theory for Organic Chemists, Ch. 5:
# Returns (h_x, n_pi_electrons, role_label)
BETA_SPEC_EV = 2.40  # Empirical spectroscopic |beta| for pi->pi* UV-Vis gap estimate (eV)
HC_EV_NM = 1239.84193


def _atom_pi_params(atom) -> tuple[float, int, str] | None:
    """Determine if an RDKit atom participates in a pi-system and return (h_X, n_pi_e, role)."""
    from rdkit import Chem
    z = atom.GetAtomicNum()
    hyb = atom.GetHybridization()
    is_arom = atom.GetIsAromatic()

    if z == 6:  # Carbon
        if is_arom or hyb in (Chem.HybridizationType.SP2, Chem.HybridizationType.SP):
            return (0.0, 1, "C (sp²/sp)")
        return None

    if z == 7:  # Nitrogen
        if is_arom:
            # Pyrrole-like NH or substituted N contributes 2 pi-e; pyridine-like =N- contributes 1
            if atom.GetTotalNumHs() >= 1 or atom.GetDegree() == 3:
                return (1.5, 2, "N: (pyrrole)")
            return (0.5, 1, "=N- (pyridine)")
        if hyb in (Chem.HybridizationType.SP2, Chem.HybridizationType.SP):
            has_double = any(b.GetBondTypeAsDouble() >= 2.0 for b in atom.GetBonds())
            if has_double:
                return (0.5, 1, "=N- (imine/nitrile)")
            return (1.5, 2, "N: (conjugué)")
        return None

    if z == 8:  # Oxygen
        if is_arom:
            return (2.0, 2, "O: (furane)")
        has_double = any(b.GetBondTypeAsDouble() >= 2.0 for b in atom.GetBonds())
        if has_double:
            return (1.0, 1, "=O (carbonyle)")
        # Phenol / ester / enol oxygen adjacent to an sp2/aromatic atom
        if any(nb.GetIsAromatic() or nb.GetHybridization() in (Chem.HybridizationType.SP2, Chem.HybridizationType.SP)
               for nb in atom.GetNeighbors()):
            return (2.0, 2, "O: (conjugué)")
        return None

    if z == 16:  # Sulfur
        if is_arom:
            return (1.0, 2, "S: (thiophène)")
        if any(b.GetBondTypeAsDouble() >= 2.0 for b in atom.GetBonds()):
            return (0.5, 1, "=S (thiocarbonyle)")
        return None

    return None


def _bond_k_param(a1, a2) -> float:
    """Streitwieser resonance integral scaling k_XY for a pi bond."""
    pair = tuple(sorted((a1.GetAtomicNum(), a2.GetAtomicNum())))
    if pair == (6, 6):
        return 1.0
    if pair == (6, 7):
        return 0.9
    if pair == (6, 8):
        return 0.9
    if pair == (6, 16):
        return 0.7
    return 0.8


def jacobi_eigen_symmetric(matrix: list[list[float]], tol: float = 1e-12, max_sweeps: int = 120) -> tuple[list[float], list[list[float]]]:
    """Exact pure-Python Jacobi eigensolver for a real symmetric n x n matrix.

    Returns (eigenvalues, eigenvectors) where eigenvectors[k] is the normalized eigenvector
    corresponding to eigenvalues[k].
    """
    n = len(matrix)
    A = [row[:] for row in matrix]
    V = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]

    for _ in range(max_sweeps):
        max_off = 0.0
        p, q = 0, 1
        for i in range(n):
            for j in range(i + 1, n):
                val = abs(A[i][j])
                if val > max_off:
                    max_off = val
                    p, q = i, j
        if max_off < tol:
            break

        app, aqq, apq = A[p][p], A[q][q], A[p][q]
        if abs(app - aqq) < 1e-15:
            theta = math.pi / 4.0 if apq > 0 else -math.pi / 4.0
        else:
            tau = (aqq - app) / (2.0 * apq)
            t = math.copysign(1.0 / (abs(tau) + math.sqrt(1.0 + tau * tau)), tau)
            c = 1.0 / math.sqrt(1.0 + t * t)
            s = t * c
            theta = None

        if theta is not None:
            c = math.cos(theta)
            s = math.sin(theta)

        for i in range(n):
            if i != p and i != q:
                aip, aiq = A[i][p], A[i][q]
                A[i][p] = A[p][i] = c * aip - s * aiq
                A[i][q] = A[q][i] = s * aip + c * aiq

        A[p][p] = c * c * app - 2.0 * s * c * apq + s * s * aqq
        A[q][q] = s * s * app + 2.0 * s * c * apq + c * c * aqq
        A[p][q] = A[q][p] = 0.0

        for i in range(n):
            vip, viq = V[i][p], V[i][q]
            V[i][p] = c * vip - s * viq
            V[i][q] = s * vip + c * viq

    evals = [A[i][i] for i in range(n)]
    evecs = [[V[row][col] for row in range(n)] for col in range(n)]
    return evals, evecs


def compute_huckel(mol) -> dict:
    """Compute Hückel MO energies, HOMO/LUMO gap, aromaticity, bond orders, and pi-charges."""
    # Identify all candidate pi atoms
    pi_info: dict[int, tuple[float, int, str]] = {}
    for atom in mol.GetAtoms():
        info = _atom_pi_params(atom)
        if info is not None:
            pi_info[atom.GetIdx()] = info

    # Build adjacency among pi atoms and pick the largest connected component with >= 2 atoms
    adj: dict[int, list[int]] = {idx: [] for idx in pi_info}
    for bond in mol.GetBonds():
        u, v = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        if u in pi_info and v in pi_info:
            adj[u].append(v)
            adj[v].append(u)

    visited: set[int] = set()
    best_comp: list[int] = []
    for start in sorted(pi_info):
        if start in visited:
            continue
        comp: list[int] = []
        q = deque([start])
        visited.add(start)
        while q:
            cur = q.popleft()
            comp.append(cur)
            for nb in adj[cur]:
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        if len(comp) > len(best_comp):
            best_comp = sorted(comp)

    if len(best_comp) < 2:
        return {
            "prediction": no_prediction(
                "no conjugated pi-system (>= 2 sp2/sp atoms) detected in this molecule",
                "Hückel MO theory applies to conjugated pi-systems (alkenes, aromatics, carbonyls, heterocycles).",
            ),
            "n_pi_atoms": len(best_comp),
            "confidence": "medium",
        }

    n = len(best_comp)
    idx_to_pos = {atom_idx: i for i, atom_idx in enumerate(best_comp)}

    # Construct dimensionless Hückel matrix X where H = alpha*I + beta*X (beta < 0, so larger x = lower energy)
    X = [[0.0] * n for _ in range(n)]
    n_pi_electrons = 0
    for i, a_idx in enumerate(best_comp):
        h_x, n_e, _ = pi_info[a_idx]
        X[i][i] = h_x
        n_pi_electrons += n_e

    pi_bonds: list[tuple[int, int, float]] = []
    for bond in mol.GetBonds():
        u, v = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        if u in idx_to_pos and v in idx_to_pos:
            i, j = idx_to_pos[u], idx_to_pos[v]
            k_xy = _bond_k_param(mol.GetAtomWithIdx(u), mol.GetAtomWithIdx(v))
            X[i][j] = X[j][i] = k_xy
            pi_bonds.append((u, v, k_xy))

    evals, evecs = jacobi_eigen_symmetric(X)
    # Sort descending by x_k (since E_k = alpha + x_k*beta and beta < 0 -> lowest energy first!)
    order = sorted(range(n), key=lambda k: evals[k], reverse=True)
    evals = [round(evals[k], 6) for k in order]
    evecs = [evecs[k] for k in order]

    # Aufbau + Hund's rule filling for degenerate orbitals (tol 1e-4)
    occupancies = [0] * n
    rem = n_pi_electrons
    i = 0
    while i < n and rem > 0:
        # Find degenerate group
        j = i + 1
        while j < n and abs(evals[j] - evals[i]) < 1e-4:
            j += 1
        deg = j - i
        if rem >= 2 * deg:
            for k in range(i, j):
                occupancies[k] = 2
            rem -= 2 * deg
        elif rem >= deg:
            for k in range(i, j):
                occupancies[k] = 1
            rem -= deg
            for k in range(i, i + rem):
                occupancies[k] += 1
            rem = 0
        else:
            for k in range(i, i + rem):
                occupancies[k] = 1
            rem = 0
        i = j

    # Identify HOMO / LUMO (or SOMO if open-shell)
    occ_indices = [k for k, o in enumerate(occupancies) if o > 0]
    unocc_indices = [k for k, o in enumerate(occupancies) if o < 2]
    homo_idx = occ_indices[-1] if occ_indices else 0
    lumo_idx = unocc_indices[0] if unocc_indices else None
    is_open_shell = any(o == 1 for o in occupancies)

    homo_x = evals[homo_idx]
    lumo_x = evals[lumo_idx] if lumo_idx is not None else None
    gap_beta = round(homo_x - lumo_x, 4) if lumo_x is not None else None
    gap_ev = round(gap_beta * BETA_SPEC_EV, 3) if gap_beta is not None else None
    lambda_max_nm = round(HC_EV_NM / gap_ev, 1) if gap_ev and gap_ev > 0.05 else None

    # Total pi energy (in units of beta relative to n_e * alpha) & Delocalization energy
    total_pi_beta = sum(o * x for o, x in zip(occupancies, evals))
    # Reference localized energy: n_e/2 isolated ethylene pi bonds (2*beta each) + heteroatom lone pairs
    localized_beta = sum(pi_info[a_idx][0] * pi_info[a_idx][1] for a_idx in best_comp)
    c_pi_pairs = sum(1 for a_idx in best_comp if pi_info[a_idx][1] == 1) // 2
    localized_beta += 2.0 * c_pi_pairs
    deloc_beta = round(total_pi_beta - localized_beta, 4)

    # Aromaticity classification
    is_monocyclic = len(pi_bonds) == n and all(len(adj[a]) == 2 for a in best_comp)
    if is_monocyclic:
        if n_pi_electrons % 4 == 2:
            aromaticity = f"Aromatique (cycle plan 4n+2, {n_pi_electrons} e⁻ π)"
        elif n_pi_electrons % 4 == 0:
            aromaticity = f"Antiaromatique (cycle 4n, {n_pi_electrons} e⁻ π · couche ouverte)"
        else:
            aromaticity = f"Cycle conjugué radicalaire ({n_pi_electrons} e⁻ π)"
    elif any(mol.GetAtomWithIdx(a).GetIsAromatic() for a in best_comp):
        aromaticity = f"Système π aromatique conjugué ({n_pi_electrons} e⁻ π sur {n} atomes)"
    else:
        aromaticity = f"Système π conjugué acyclique / polyénique ({n_pi_electrons} e⁻ π)"

    # Pi-electron densities q_i and net pi-charges
    atoms_out: list[dict] = []
    for pos, a_idx in enumerate(best_comp):
        atom = mol.GetAtomWithIdx(a_idx)
        q_pi = sum(occupancies[k] * (evecs[k][pos] ** 2) for k in range(n))
        z_pi = pi_info[a_idx][1]
        net_q = round(z_pi - q_pi, 4)
        atoms_out.append({
            "atom_index": a_idx,
            "symbol": atom.GetSymbol(),
            "label": f"{atom.GetSymbol()}{a_idx + 1}",
            "role": pi_info[a_idx][2],
            "pi_density": round(q_pi, 4),
            "net_pi_charge": net_q,
        })

    # Coulson pi-bond orders
    bonds_out: list[dict] = []
    for u, v, _ in pi_bonds:
        i, j = idx_to_pos[u], idx_to_pos[v]
        p_ij = sum(occupancies[k] * evecs[k][i] * evecs[k][j] for k in range(n))
        bonds_out.append({
            "atoms": [f"{mol.GetAtomWithIdx(u).GetSymbol()}{u + 1}", f"{mol.GetAtomWithIdx(v).GetSymbol()}{v + 1}"],
            "pi_bond_order": round(p_ij, 4),
        })

    orbitals_out: list[dict] = []
    for k in range(n):
        tag = ""
        if is_open_shell and occupancies[k] == 1:
            tag = "SOMO"
        elif k == homo_idx:
            tag = "HOMO"
        elif k == lumo_idx:
            tag = "LUMO"
        orbitals_out.append({
            "index": k + 1,
            "energy_beta": round(evals[k], 4),
            "occupancy": occupancies[k],
            "tag": tag,
            "coefficients": [round(c, 4) for c in evecs[k]],
        })

    return {
        "n_pi_atoms": n,
        "n_pi_electrons": n_pi_electrons,
        "aromaticity": aromaticity,
        "is_open_shell": is_open_shell,
        "homo_beta": round(homo_x, 4),
        "lumo_beta": round(lumo_x, 4) if lumo_x is not None else None,
        "homo_lumo_gap_beta": gap_beta,
        "homo_lumo_gap_eV": gap_ev,
        "uv_vis_lambda_max_nm": lambda_max_nm,
        "total_pi_energy_beta": round(total_pi_beta, 4),
        "delocalization_energy_beta": deloc_beta,
        "orbitals": orbitals_out,
        "atoms": atoms_out,
        "bonds": bonds_out,
        "method": "Méthode de Hückel simple (HMO) avec paramètres hétéroatomes de Streitwieser (1961) + diagonalisation de Jacobi exacte",
        "source": "Streitwieser, Molecular Orbital Theory for Organic Chemists (1961) ; β_spec = −2,40 eV (estim. UV-Vis π→π*)",
        "confidence": "medium",
        "disclaimer": "Modèle HMO (électrons π uniquement, géométrie plane idéale). Les énergies en unités |β| et ordres de liaison de Coulson sont exacts dans le modèle ; λ_max UV-Vis est une estimation semi-empirique.",
    }
