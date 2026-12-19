"""Dynamic Elementary Mechanism Generator (v3.0.0 — offline, RDKit SMIRKS + reactive-site analysis).

Given ANY organic substrate + reagent pair (SMILES), analyzes nucleophilic, electrophilic,
acidic, and leaving-group sites, selects chemically valid elementary pathways across 11
organic families (SN2, SN1, E2 Zaitsev, SEAr o/p vs meta via Wheland σ-complex, SNAc via
tetrahedral intermediate, Aldol addition, NaBH4 hydride reduction, Grignard/CN- carbonyl
addition, Markovnikov alkene HX addition, epoxide ring-opening, Brønsted acid-base),
generates real sanitized RDKit intermediate structures at every step with explicit
curved-arrow notation, charge-conservation verification, and a quantitative qualitative
ΔG‡ reaction-coordinate energy profile.
"""
from rdkit import Chem
from rdkit.Chem import rdChemReactions

from core.result import no_prediction
from engine.draw import structure


def _clean_mol(mol):
    """Sanitize and return (canonical_smiles, clean_mol) or None if invalid."""
    try:
        for a in mol.GetAtoms():
            if not a.GetIsAromatic():
                a.SetNumExplicitHs(0)
                a.SetNoImplicit(False)
        mol.UpdatePropertyCache(strict=False)
        Chem.SanitizeMol(mol)
        smi = Chem.MolToSmiles(mol, canonical=True)
        m2 = Chem.MolFromSmiles(smi)
        if m2 is None:
            return None
        return smi, m2
    except Exception:
        return None


def _run_rxn(smirks: str, reactants: tuple) -> list[list[tuple[str, object]]]:
    """Run an RDKit SMIRKS transform and return unique sanitized product tuples."""
    rxn = rdChemReactions.ReactionFromSmarts(smirks)
    if rxn is None:
        return []
    try:
        raw_sets = rxn.RunReactants(reactants)
    except Exception:
        return []
    seen: set[tuple[str, ...]] = set()
    out: list[list[tuple[str, object]]] = []
    for prod_tuple in raw_sets:
        cleaned = []
        ok = True
        for pm in prod_tuple:
            res = _clean_mol(pm)
            if res is None:
                ok = False
                break
            cleaned.append(res)
        if not ok or not cleaned:
            continue
        sig = tuple(sorted(s for s, _ in cleaned))
        if sig in seen:
            continue
        seen.add(sig)
        out.append(cleaned)
    return out


def _draw_species(species_list: list[tuple[str, object]]) -> list[dict]:
    return [
        {
            "smiles": smi,
            "charge": Chem.GetFormalCharge(m),
            "drawing": structure(m),
        }
        for smi, m in species_list
    ]


def _step_dict(num: int, title: str, kind: str, arrows: list[str],
               note: str, reactants: list[tuple[str, object]],
               products: list[tuple[str, object]], rds: bool = False) -> dict:
    q_in = sum(Chem.GetFormalCharge(m) for _, m in reactants)
    q_out = sum(Chem.GetFormalCharge(m) for _, m in products)
    return {
        "step": num,
        "title": title,
        "elementary_type": kind,
        "is_rds": rds,
        "curved_arrows": arrows,
        "explanation": note,
        "charge_in": q_in,
        "charge_out": q_out,
        "charge_conserved": q_in == q_out,
        "reactants": _draw_species(reactants),
        "products": _draw_species(products),
    }


def _build_energy_profile(family: str, steps: list[dict]) -> list[dict]:
    """Build schematic ΔG (kcal/mol) reaction-coordinate profile matching the elementary steps."""
    # Representative textbook activation barriers (kcal/mol) per mechanism family
    presets = {
        "SN2": [0.0, 19.5, -12.0],
        "E2": [0.0, 20.5, -8.5],
        "SN1": [0.0, 22.0, 14.5, 18.0, 5.0, 9.5, -7.0],
        "SNAc": [0.0, 16.5, 9.0, 13.5, -4.0, 2.0, -16.0],
        "SEAr": [0.0, 21.5, 13.5, 16.0, -14.0],
        "Aldol": [0.0, 15.0, 8.5, 18.5, 3.0, 8.0, -5.5],
        "Réduction hydrure": [0.0, 14.5, -6.0, 1.0, -18.0],
        "Addition nucléophile": [0.0, 15.5, -5.0, 2.0, -16.5],
        "Addition électrophile (AdE)": [0.0, 20.0, 12.5, 16.0, -11.0],
        "Ouverture d'époxyde (SN2)": [0.0, 17.0, -10.0, -4.0, -18.0],
        "Acide–Base": [0.0, 6.0, -15.0],
    }
    n = len(steps)
    expected_len = 2 * n + 1
    vals = presets.get(family)
    if not vals or len(vals) != expected_len:
        # Generic profile matching exact step count
        vals = [0.0]
        for i, st in enumerate(steps):
            barrier = 21.0 if st.get("is_rds") else 13.5
            vals.append(barrier)
            vals.append(-10.0 if i == n - 1 else (9.5 if st.get("is_rds") else 4.0))

    nodes: list[dict] = [{"label": "Réactifs", "type": "reactants", "rel_g_kcal": vals[0], "step_index": 0, "is_rds": False, "hammond": ""}]
    for i, st in enumerate(steps):
        g_prev = vals[2 * i]
        g_ts = vals[2 * i + 1]
        g_next = vals[2 * i + 2]
        hammond = "TS tardif (proche de l'intermédiaire, postulat de Hammond)" if g_next > g_prev else "TS précoce (proche des réactifs, postulat de Hammond)"
        nodes.append({
            "label": f"TS{i + 1}" + (" (RDS)" if st.get("is_rds") else ""),
            "type": "ts",
            "rel_g_kcal": g_ts,
            "step_index": i,
            "is_rds": bool(st.get("is_rds")),
            "hammond": hammond,
        })
        if i < n - 1:
            nodes.append({
                "label": f"Int{i + 1}",
                "type": "intermediate",
                "rel_g_kcal": g_next,
                "step_index": i,
                "is_rds": False,
                "hammond": f"Intermédiaire isolable après étape {i + 1}",
            })
        else:
            nodes.append({
                "label": "Produits",
                "type": "products",
                "rel_g_kcal": g_next,
                "step_index": i,
                "is_rds": False,
                "hammond": f"ΔG° globale ≈ {g_next:+.1f} kcal/mol (schématique)",
            })
    return nodes


def analyze_reactive_sites(mol) -> list[dict]:
    """Detect electrophilic, nucleophilic, acidic, and leaving-group sites on a molecule."""
    patterns = [
        ("Chlorure d'acyle (très électrophile)", "electrophile", "[CX3](=O)[Cl,Br]"),
        ("Anhydride (électrophile)", "electrophile", "[CX3](=O)[OX2][CX3]=O"),
        ("Aldéhyde (C=O électrophile)", "electrophile", "[CX3H1](=O)[#6,#1]"),
        ("Cétone (C=O électrophile)", "electrophile", "[CX3](=O)([#6])[#6]"),
        ("Ester (C=O électrophile)", "electrophile", "[CX3](=O)[OX2][#6]"),
        ("Époxyde (cycle tendu électrophile)", "electrophile", "[CX4]1[OX2][CX4]1"),
        ("Cycle aromatique (nucléophile π · SEAr)", "nucleophile", "c1ccccc1"),
        ("Halogénure d'alkyle 1°/Me (SN2)", "leaving_group", "[CX4;H3,H2][Cl,Br,I]"),
        ("Halogénure d'alkyle 2° (SN2/E2)", "leaving_group", "[CX4H1][Cl,Br,I]"),
        ("Halogénure d'alkyle 3° (SN1/E2)", "leaving_group", "[CX4H0][Cl,Br,I]"),
        ("Alcène (π nucléophile)", "nucleophile", "[CX3]=[CX3]"),
        ("Acide carboxylique (H acide)", "acid", "[CX3](=O)[OX2H1]"),
        ("Amine (doublet N nucléophile)", "nucleophile", "[NX3;H3,H2,H1;!$(NC=O)]"),
        ("Alcool / Eau (doublet O nucléophile)", "nucleophile", "[OX2;H2,H1;!$(OC=O)]"),
        ("Base forte encombrée t-BuO⁻ (E2)", "nucleophile", "[O-]C(C)(C)C"),
        ("Anion oxygéné HO⁻ / RO⁻ (nucléophile/base)", "nucleophile", "[O-;H1,H0]"),
        ("Cyanure CN⁻ (nucléophile fort)", "nucleophile", "[C-]#N"),
        ("Organomagnésien R-MgBr (carbanion)", "nucleophile", "[#6][Mg]Br"),
        ("Borohydrure BH₄⁻ (donneur d'hydrure H⁻)", "nucleophile", "[BH4-]"),
        ("Ion nitronium NO₂⁺ (électrophile SEAr)", "electrophile", "[N+](=O)=O"),
        ("Dibrome Br₂ (électrophile SEAr)", "electrophile", "BrBr"),
        ("Acide halohydrique H-X (électrophile H⁺)", "acid", "[Cl,Br,I;H1]"),
    ]
    found: list[dict] = []
    for label, role, smarts in patterns:
        pat = Chem.MolFromSmarts(smarts)
        if pat is not None and mol.HasSubstructMatch(pat):
            found.append({"label": label, "role": role})
    return found


def _try_e2(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """E2 concerted anti-periplanar elimination (Zaitsev regioselectivity) with strong/bulky base."""
    # Trigger E2 for: bulky tert-butoxide on any halide with β-H, OR any alkoxide/HO- on 3° halide
    is_bulky = reag_m.HasSubstructMatch(Chem.MolFromSmarts("[O-]C(C)(C)C"))
    is_alkoxide = reag_m.HasSubstructMatch(Chem.MolFromSmarts("[O-;H0,H1]"))
    if not is_alkoxide:
        return None
    is_tert_halide = sub_m.HasSubstructMatch(Chem.MolFromSmarts("[CX4H0][Cl,Br,I]"))
    if not is_bulky and not is_tert_halide:
        return None

    for hal in ("Cl", "Br", "I"):
        smirks = f"[CX4;H3,H2,H1:1]-[CX4:2][{hal}:3].[O-:4]>>[C:1]=[C:2].[O+0:4].[{hal}-:3]"
        cands = _run_rxn(smirks, (sub_m, reag_m))
        if not cands:
            continue

        def _alkene_sub_score(mol) -> int:
            best = 0
            for b in mol.GetBonds():
                if b.GetBondType() == Chem.BondType.DOUBLE:
                    a1, a2 = b.GetBeginAtom(), b.GetEndAtom()
                    if a1.GetAtomicNum() == 6 and a2.GetAtomicNum() == 6:
                        s = sum(1 for nb in a1.GetNeighbors() if nb.GetIdx() != a2.GetIdx() and nb.GetAtomicNum() == 6)
                        s += sum(1 for nb in a2.GetNeighbors() if nb.GetIdx() != a1.GetIdx() and nb.GetAtomicNum() == 6)
                        best = max(best, s)
            return best

        # Zaitsev favors most substituted alkene; bulky t-BuO- on 3° can note Hofmann competition
        cands.sort(key=lambda tup: _alkene_sub_score(tup[0][1]), reverse=not is_bulky)
        chosen = cands[0]
        regio = "Hofmann (alcène moins encombré · base volumineuse t-BuO⁻)" if is_bulky else "Zaitsev (alcène le plus substitué)"
        step1 = _step_dict(
            1, f"Élimination concertée anti-périplanaire ({regio})", "E2",
            [f"RO⁻ ──► H–C(β)  |  C–H ──► C=C  |  C–{hal} ──► {hal}⁻"],
            f"Mécanisme concerté bimoléculaire (v = k[R-X][Base]). L'arrachement du proton β en géométrie anti-périplanaire (180°) forme simultanément la liaison π et expulse {hal}⁻ ({regio}).",
            [(sub_s, sub_m), (reag_s, reag_m)], chosen, rds=True,
        )
        return {
            "mechanism_name": f"Élimination bimoléculaire E2 ({'Hofmann' if is_bulky else 'Zaitsev'})",
            "family": "E2",
            "confidence": "high",
            "steps": [step1],
            "final_products": _draw_species(chosen),
            "source": "Clayden 2e, Ch. 17 (Éliminations E2, règles de Zaitsev et Hofmann)",
        }
    return None


def _try_sear(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """Electrophilic Aromatic Substitution (SEAr) via Wheland arenium σ-complex (o/p vs meta)."""
    if not sub_m.HasSubstructMatch(Chem.MolFromSmarts("c1ccccc1")):
        return None

    is_nitration = reag_s in ("O=[N+]=O", "[O]=[N+]=[O]")
    is_bromination = reag_s == "BrBr"
    if not (is_nitration or is_bromination):
        return None

    edg = sub_m.HasSubstructMatch(Chem.MolFromSmarts("c[OX2,NX3,CH3,CH2]"))
    ewg = any(sub_m.HasSubstructMatch(Chem.MolFromSmarts(p)) for p in ("c[N+](=O)[O-]", "cC#N", "cC(=O)"))
    if edg and not ewg:
        regio_note = "Orientation para/ortho (substituant donneur +M/+I activant)"
        pos_kek = "[CH1:1]1=[C:2]-[C:3]=[C;!H1:4]-[C:5]=[C:6]-1"
    elif ewg and not edg:
        regio_note = "Orientation méta (substituant attracteur -M/-I désactivant)"
        pos_kek = "[CH1:1]1=[C:2]-[C;!H1:3]=[C:4]-[C:5]=[C:6]-1"
    else:
        regio_note = "Benzène non substitué (positions équivalentes)"
        pos_kek = "[CH1:1]1=[C:2]-[C:3]=[C:4]-[C:5]=[C:6]-1"

    sub_kek = Chem.Mol(sub_m)
    try:
        Chem.Kekulize(sub_kek, clearAromaticFlags=True)
    except Exception:
        return None
    fallback_kek = "[CH1:1]1=[C:2]-[C:3]=[C:4]-[C:5]=[C:6]-1"

    if is_nitration:
        s1 = f"{pos_kek}.[N+:7](=[O:8])=[O:9]>>[C:1]1([N+:7](=[O:8])[O-:9])-[C+:2]-[C:3]=[C:4]-[C:5]=[C:6]-1"
        s2 = "[C:1]1([N+:7](=[O:8])[O-:9])-[C+:2]-[C:3]=[C:4]-[C:5]=[C:6]-1>>[C:1]1([N+:7](=[O:8])[O-:9])=[C+0:2]-[C:3]=[C:4]-[C:5]=[C:6]-1"
        e_label, rxn_title = "NO₂⁺", "Nitration électrophile aromatique (SEAr · 2 étapes)"
        e_reactants = [(sub_s, sub_m), (reag_s, reag_m)]
        arr1 = "Cycle aromatique (π) ──► NO₂⁺ (perte d'aromaticité → complexe σ de Wheland)"
        arr2 = "HSO₄⁻ / H₂O ──► H–C(sp³)  |  C–H ──► cycle aromatique (réaromatisation)"
        r1 = _run_rxn(s1, (sub_kek, reag_m))
        if not r1:
            r1 = _run_rxn(f"{fallback_kek}.[N+:7](=[O:8])=[O:9]>>[C:1]1([N+:7](=[O:8])[O-:9])-[C+:2]-[C:3]=[C:4]-[C:5]=[C:6]-1", (sub_kek, reag_m))
        if not r1:
            return None
        wheland = r1[0][0]
        r2 = _run_rxn(s2, (wheland[1],))
        if not r2:
            return None
        prod = r2[0][0]
        h_m = Chem.MolFromSmiles("[H+]")
        step1_prods = [wheland]
        step2_reacts = [wheland]
        step2_prods = [prod, ("[H+]", h_m)]
    else:
        s1 = f"{pos_kek}.[Br:7][Br:8]>>[C:1]1([Br:7])-[C+:2]-[C:3]=[C:4]-[C:5]=[C:6]-1.[Br-:8]"
        s2 = "[C:1]1([Br:7])-[C+:2]-[C:3]=[C:4]-[C:5]=[C:6]-1>>[C:1]1([Br:7])=[C+0:2]-[C:3]=[C:4]-[C:5]=[C:6]-1"
        e_label, rxn_title = "Br₂ / FeBr₃", "Bromation électrophile aromatique (SEAr · 2 étapes)"
        e_reactants = [(sub_s, sub_m), (reag_s, reag_m)]
        arr1 = "Cycle aromatique (π) ──► Br–Br (polarisé par FeBr₃)  |  Br–Br ──► Br⁻"
        arr2 = "FeBr₄⁻ ──► H–C(sp³)  |  C–H ──► cycle aromatique (réaromatisation + HBr)"
        r1 = _run_rxn(s1, (sub_kek, reag_m))
        if not r1:
            r1 = _run_rxn(f"{fallback_kek}.[Br:7][Br:8]>>[C:1]1([Br:7])-[C+:2]-[C:3]=[C:4]-[C:5]=[C:6]-1.[Br-:8]", (sub_kek, reag_m))
        if not r1:
            return None
        wheland, br_minus = r1[0][0], r1[0][1]
        r2 = _run_rxn(s2, (wheland[1],))
        if not r2:
            return None
        prod = r2[0][0]
        hbr_m = Chem.MolFromSmiles("Br")
        step1_prods = [wheland, br_minus]
        step2_reacts = [wheland, br_minus]
        step2_prods = [prod, ("Br", hbr_m)]

    steps = [
        _step_dict(
            1, f"Attaque électrophile de {e_label} → complexe σ de Wheland", "Addition sur arène (RDS)",
            [arr1],
            f"Étape cinétiquement déterminante (perte d'aromaticité ~36 kcal/mol). {regio_note}. Le carbocation arénium (complexe σ) est délocalisé sur 3 positions du cycle.",
            e_reactants, step1_prods, rds=True,
        ),
        _step_dict(
            2, "Réaromatisation rapide par perte de H⁺", "Élimination β",
            [arr2],
            "L'arrachement du proton sur le carbone sp³ restaure immédiatement le système aromatique 6π très stable.",
            step2_reacts, step2_prods, rds=False,
        ),
    ]
    return {
        "mechanism_name": rxn_title,
        "family": "SEAr",
        "confidence": "high",
        "steps": steps,
        "final_products": _draw_species([prod]),
        "source": "Clayden 2e, Ch. 21 (Substitution électrophile aromatique, complexe σ de Wheland)",
    }


def _try_hydride_red(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """Nucleophilic hydride reduction of aldehyde/ketone by NaBH4 ([BH4-])."""
    if reag_s != "[BH4-]":
        return None
    r1 = _run_rxn(
        "[CX3;H1,H0;!$(C(=O)[O,N,Cl,Br,I]):1]=[O:2]>>[C:1][O-:2]",
        (sub_m,),
    )
    if not r1:
        return None
    alk = r1[0][0]
    prot = _run_rxn("[O-:1]>>[O+0:1]", (alk[1],))
    if not prot:
        return None
    alc = prot[0][0]
    bh3_m = Chem.MolFromSmiles("B")
    h3o_m = Chem.MolFromSmiles("[OH3+]")
    h2o_m = Chem.MolFromSmiles("O")
    steps = [
        _step_dict(
            1, "Transfert d'hydrure H⁻ de BH₄⁻ sur le carbonyle", "Addition nucléophile (H⁻)",
            ["H₃B–H⁻ ──► C=O  |  C=O ──► O⁻ (libération de BH₃)"],
            "L'ion borohydrure transfère un ion hydrure H⁻ sur le carbone électrophile du carbonyle (angle de Bürgi-Dunitz), réduisant le C=O en alcoolate.",
            [(sub_s, sub_m), (reag_s, reag_m)], [alk, ("B", bh3_m)], rds=True,
        ),
        _step_dict(
            2, "Protonation de l'alcoolate (workup aqueux)", "Transfert de H⁺",
            ["R₂CH–O⁻ ──► H–OH₂⁺  |  H–O ──► H₂O"],
            "Protonation de l'alcoolate par le solvant protique (MeOH / H₃O⁺) donnant l'alcool 1° (aldéhyde) ou 2° (cétone).",
            [alk, ("[OH3+]", h3o_m)], [alc, ("O", h2o_m)], rds=False,
        ),
    ]
    return {
        "mechanism_name": "Réduction de carbonyle par NaBH₄ (2 étapes)",
        "family": "Réduction hydrure",
        "confidence": "high",
        "steps": steps,
        "final_products": _draw_species([alc]),
        "source": "Clayden 2e, Ch. 6 (Réduction des aldéhydes et cétones par les hydrures)",
    }


def _try_aldol(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """Base-catalyzed self-aldol addition of an enolizable aldehyde/ketone with HO-."""
    if reag_s != "[OH-]":
        return None
    # Match enolizable aldehyde or ketone (exclude esters/acids/amides/halides)
    r_enol = _run_rxn(
        "[CX4;H3,H2,H1:1]-[CX3;H1,H0;!$(C(=O)[O,N,Cl,Br,I]):2]=[O:3].[O-;H1:4]>>[C:1]=[C:2][O-:3].[O+0:4]",
        (sub_m, reag_m),
    )
    if not r_enol:
        return None
    enolate, h2o = r_enol[0][0], r_enol[0][1]
    r_add = _run_rxn(
        "[C:1]=[C:2][O-:3].[CX3;H1,H0;!$(C(=O)[O,N,Cl,Br,I]):4]=[O:5]>>[C:1]([C:4][O-:5])[C:2]=[O+0:3]",
        (enolate[1], sub_m),
    )
    if not r_add:
        return None
    beta_alk = r_add[0][0]
    r_prot = _run_rxn("[O-:1].[OH2:2]>>[O+0:1].[O-;H1:2]", (beta_alk[1], h2o[1]))
    if not r_prot:
        return None
    aldol_prod, oh_regen = r_prot[0][0], r_prot[0][1]
    steps = [
        _step_dict(
            1, "Déprotonation en α → formation de l'énolate", "Acide–Base",
            ["HO⁻ ──► H–C(α)  |  C–H ──► C=C  |  C=O ──► O⁻"],
            "L'ion hydroxyde arrache un proton acide en α du carbonyle (pKa ~ 17–20) pour former un énolate stabilisé par résonance.",
            [(sub_s, sub_m), (reag_s, reag_m)], [enolate, h2o], rds=False,
        ),
        _step_dict(
            2, "Attaque nucléophile de l'énolate sur un 2ᵉ carbonyle", "Addition C–C (RDS)",
            ["O⁻ ──► C=O  |  C=C (π) ──► C=O(2)  |  C=O(2) ──► O⁻"],
            "Étape cinétiquement déterminante : le carbone α nucléophile de l'énolate forme une nouvelle liaison C–C avec une seconde molécule de carbonyle.",
            [enolate, (sub_s, sub_m)], [beta_alk], rds=True,
        ),
        _step_dict(
            3, "Protonation → β-hydroxycarbonyle (aldol) + régénération de HO⁻", "Transfert de H⁺",
            ["R–O⁻ ──► H–OH  |  H–O ──► HO⁻ (catalyseur régénéré)"],
            "L'alcoolate β est protoné par l'eau, livrant l'aldol neutre et régénérant le catalyseur HO⁻ (à chaud, déshydratation E1cb en énone α,β-insaturée).",
            [beta_alk, h2o], [aldol_prod, oh_regen], rds=False,
        ),
    ]
    return {
        "mechanism_name": "Addition aldolique catalysée par HO⁻ (3 étapes)",
        "family": "Aldol",
        "confidence": "high",
        "steps": steps,
        "final_products": _draw_species([aldol_prod]),
        "source": "Clayden 2e, Ch. 26 (Réaction d'aldolisation)",
    }


def _try_sn2(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """SN2 concerted backside attack on Me / 1° / 2° alkyl halide."""
    for hal in ("Cl", "Br", "I"):
        anionic_rules = [
            (f"[CX4;H3,H2,H1:1][{hal}:2].[O-:3]>>[C:1][O+0:3].[{hal}-:2]",
             f"Nu⁻ ──► C(sp³)  |  C–{hal} ──► {hal}⁻ (inversion de Walden)"),
            (f"[CX4;H3,H2,H1:1][{hal}:2].[S-:3]>>[C:1][S+0:3].[{hal}-:2]",
             f"RS⁻ ──► C(sp³)  |  C–{hal} ──► {hal}⁻ (inversion de Walden)"),
            (f"[CX4;H3,H2,H1:1][{hal}:2].[C-:3]#[N:4]>>[C:1][C+0:3]#[N:4].[{hal}-:2]",
             f"⁻C≡N ──► C(sp³)  |  C–{hal} ──► {hal}⁻ (allongement de chaîne carbonée)"),
        ]
        for smirks, arrow in anionic_rules:
            res = _run_rxn(smirks, (sub_m, reag_m))
            if res:
                prods = res[0]
                step1 = _step_dict(
                    1, "Attaque nucléophile concertée (SN2)", "SN2",
                    [arrow],
                    "Mécanisme concerté en une seule étape (ordre global 2 : v = k[R-X][Nu⁻]). "
                    "L'attaque dorsale par rapport au groupe partant provoque une inversion de configuration (Walden).",
                    [(sub_s, sub_m), (reag_s, reag_m)], prods, rds=True,
                )
                return {
                    "mechanism_name": "Substitution nucléophile bimoléculaire (SN2)",
                    "family": "SN2",
                    "confidence": "high",
                    "steps": [step1],
                    "final_products": _draw_species(prods),
                    "source": "Clayden, Greeves & Warren, Organic Chemistry 2e, Ch. 15",
                }

        res_n = _run_rxn(
            f"[CX4;H3,H2,H1:1][{hal}:2].[NX3;H3,H2,H1;!$(NC=O):3]>>[C:1][N+:3].[{hal}-:2]",
            (sub_m, reag_m),
        )
        if res_n:
            inter = res_n[0]
            amm_s, amm_m = inter[0]
            deprot = _run_rxn("[N+;H3,H2,H1:1]>>[N+0:1]", (amm_m,))
            steps = [
                _step_dict(
                    1, "Attaque nucléophile de l'amine (SN2)", "SN2",
                    [f"R₂HN: ──► C(sp³)  |  C–{hal} ──► {hal}⁻ (inversion de Walden)"],
                    "Le doublet non liant de l'azote attaque le carbone électrophile en dorsale et expulse l'halogénure, formant un ion ammonium.",
                    [(sub_s, sub_m), (reag_s, reag_m)], inter, rds=True,
                )
            ]
            final = inter
            if deprot:
                amine_prod = deprot[0][0]
                hx_m = Chem.MolFromSmiles(hal)
                hx_pair = [amine_prod]
                if hx_m is not None:
                    hx_pair.append((Chem.MolToSmiles(hx_m, canonical=True), hx_m))
                steps.append(_step_dict(
                    2, "Déprotonation de l'ion ammonium", "Transfert de H⁺",
                    ["Base: ──► H–N⁺  |  H–N⁺ ──► N: (neutralisation)"],
                    "Une base (excès d'amine ou solvant) arrache le proton de l'ion ammonium pour libérer l'amine substituée neutre.",
                    inter, hx_pair, rds=False,
                ))
                final = hx_pair
            return {
                "mechanism_name": "Alkylation d'amine par substitution SN2 (2 étapes)",
                "family": "SN2",
                "confidence": "high",
                "steps": steps,
                "final_products": _draw_species(final),
                "source": "Clayden 2e, Ch. 15",
            }
    return None


def _try_sn1(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """SN1 3-step solvolysis on tertiary alkyl halide with H2O / ROH."""
    alc_pat = Chem.MolFromSmarts("[OX2;H2,H1;!$(OC=O)]")
    if not reag_m.HasSubstructMatch(alc_pat):
        return None
    for hal in ("Cl", "Br", "I"):
        het = _run_rxn(f"[CX4H0:1][{hal}:2]>>[C+:1].[{hal}-:2]", (sub_m,))
        if not het:
            continue
        carbocat_s, carbocat_m = het[0][0]
        hal_s, hal_m = het[0][1]

        att = _run_rxn("[C+:1].[OX2;H2,H1:2]>>[C+0:1][O+:2]", (carbocat_m, reag_m))
        if not att:
            continue
        ox_s, ox_m = att[0][0]
        deprot = _run_rxn("[O+;H2,H1:1]>>[O+0:1]", (ox_m,))
        if not deprot:
            continue
        final_org = deprot[0][0]
        h_plus_m = Chem.MolFromSmiles("[H+]")
        final_step = [final_org, ("[H+]", h_plus_m)]

        steps = [
            _step_dict(
                1, "Ionisation lente → formation du carbocation 3°", "Hétérolyse (SN1)",
                [f"C–{hal} ──► {hal}⁻ (départ spontané du groupe partant)"],
                "Étape cinétiquement déterminante (v = k[R₃C-X]). Le carbocation tertiaire est stabilisé par hyperconjugaison et adopte une géométrie plane sp² (racémisation possible).",
                [(sub_s, sub_m)], [(carbocat_s, carbocat_m), (hal_s, hal_m)], rds=True,
            ),
            _step_dict(
                2, "Capture nucléophile du carbocation", "Addition nucléophile",
                ["R-ÖH ──► C⁺ (attaque sur les deux faces du plan)"],
                "Le solvant/nucléophile attaque rapidement l'orbitale vacante 2p du carbocation pour donner un ion oxonium.",
                [(carbocat_s, carbocat_m), (reag_s, reag_m)], [(ox_s, ox_m)], rds=False,
            ),
            _step_dict(
                3, "Déprotonation finale de l'ion oxonium", "Transfert de H⁺",
                ["Solvant ──► H–O⁺  |  H–O⁺ ──► O:"],
                "Déprotonation rapide donnant le produit neutre (alcool ou éther) et libérant H⁺.",
                [(ox_s, ox_m)], final_step, rds=False,
            ),
        ]
        return {
            "mechanism_name": "Substitution nucléophile monomoléculaire (SN1 · 3 étapes)",
            "family": "SN1",
            "confidence": "high",
            "steps": steps,
            "final_products": _draw_species([final_org, (hal_s, hal_m)]),
            "source": "Clayden 2e, Ch. 15",
        }
    return None


def _try_snac(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """Nucleophilic Acyl Substitution (SNAc) on acyl chloride or ester via tetrahedral intermediate."""
    combos = []
    for hal in ("Cl", "Br"):
        combos.append((
            "Acylation d'amine (chlorure d'acyle · SNAc)",
            f"[CX3:1](=[O:2])[{hal}:3].[NX3;H3,H2,H1;!$(NC=O):4]>>[C:1]([O-:2])([{hal}:3])[N+:4]",
            f"[C:1]([O-:2])([{hal}:3])[N+:4]>>[C:1](=[O+0:2])[N+:4].[{hal}-:3]",
            "[N+;H3,H2,H1:1]>>[N+0:1]",
            "R₂HN: ──► C=O  |  C=O ──► O⁻ (intermédiaire tétraédrique)",
            f"O⁻ ──► C=O  |  C–{hal} ──► {hal}⁻ (expulsion du meilleur groupe partant)",
        ))
        combos.append((
            "Estérification par halogénure d'acyle (SNAc)",
            f"[CX3:1](=[O:2])[{hal}:3].[OX2;H2,H1;!$(OC=O):4]>>[C:1]([O-:2])([{hal}:3])[O+:4]",
            f"[C:1]([O-:2])([{hal}:3])[O+:4]>>[C:1](=[O+0:2])[O+:4].[{hal}-:3]",
            "[O+;H2,H1:1]>>[O+0:1]",
            "ROH: ──► C=O  |  C=O ──► O⁻ (intermédiaire tétraédrique)",
            f"O⁻ ──► C=O  |  C–{hal} ──► {hal}⁻ (reformation de la liaison C=O)",
        ))
    combos.append((
        "Saponification d'ester par HO⁻ (SNAc)",
        "[CX3:1](=[O:2])[OX2:3][#6:4].[O-;H1:5]>>[C:1]([O-:2])([O:3][#6:4])[O+0:5]",
        "[C:1]([O-:2])([O:3][#6:4])[OX2H1:5]>>[C:1](=[O+0:2])[O+0:5].[O-:3][#6:4]",
        None,
        "HO⁻ ──► C=O  |  C=O ──► O⁻ (addition sur l'ester)",
        "O⁻ ──► C=O  |  C–OR' ──► R'O⁻ (expulsion de l'alcoolate)",
    ))

    for name, s1_smirks, s2_smirks, s3_smirks, arr1, arr2 in combos:
        r1 = _run_rxn(s1_smirks, (sub_m, reag_m))
        if not r1:
            continue
        tet_s, tet_m = r1[0][0]
        r2 = _run_rxn(s2_smirks, (tet_m,))
        if not r2:
            continue
        inter2 = r2[0]
        steps = [
            _step_dict(
                1, "Addition nucléophile → intermédiaire tétraédrique", "Addition sur C=O",
                [arr1],
                "Le nucléophile attaque le carbone sp² électrophile du carbonyle selon l'angle de Bürgi-Dunitz (~107°), rompant la liaison π C=O.",
                [(sub_s, sub_m), (reag_s, reag_m)], [(tet_s, tet_m)], rds=True,
            ),
            _step_dict(
                2, "Élimination du groupe partant (effondrement tétraédrique)", "Élimination β",
                [arr2],
                "Le doublet de O⁻ se rabat pour reformer la double liaison C=O et expulse le groupe partant.",
                [(tet_s, tet_m)], inter2, rds=False,
            ),
        ]
        final = inter2
        if s3_smirks:
            r3 = _run_rxn(s3_smirks, (inter2[0][1],))
            if r3:
                neut = r3[0][0]
                h_m = Chem.MolFromSmiles("[H+]")
                steps.append(_step_dict(
                    3, "Transfert de proton final", "Acide-Base",
                    ["Base: ──► H–X⁺  |  H–X⁺ ──► X: (neutralisation)"],
                    "Une base (ou X⁻ / solvant) capte le proton pour conduire au produit carbonylé neutre.",
                    [inter2[0]], [neut, ("[H+]", h_m)], rds=False,
                ))
                final = [neut, inter2[1]]
        else:
            ab = _run_rxn(
                "[CX3:1](=[O:2])[OX2H1:3].[O-:4][#6:5]>>[C:1](=[O:2])[O-:3].[O+0:4][#6:5]",
                (inter2[0][1], inter2[1][1]),
            )
            if ab:
                steps.append(_step_dict(
                    3, "Transfert de proton irréversible (moteur thermodynamique)", "Acide-Base",
                    ["R'O⁻ ──► H–OOC-R  |  H–O ──► RCOO⁻ (ΔpKa ≈ 11)"],
                    "L'alcoolate (pKa ~ 16) déprotonne irréversiblement l'acide carboxylique (pKa ~ 5), déplaçant totalement l'équilibre vers le carboxylate.",
                    inter2, ab[0], rds=False,
                ))
                final = ab[0]
        return {
            "mechanism_name": name,
            "family": "SNAc",
            "confidence": "high",
            "steps": steps,
            "final_products": _draw_species(final),
            "source": "Clayden 2e, Ch. 10 (Substitution nucléophile sur dérivé d'acyle)",
        }
    return None


def _try_carbonyl_add(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """Nucleophilic addition to aldehyde / ketone (Grignard or CN-)."""
    r_grig = _run_rxn(
        "[CX3;H1,H0;!$(C(=O)[O,N,Cl,Br,I]):1]=[O:2].[#6:5][Mg]Br>>[C:1]([O-:2])[#6:5]",
        (sub_m, reag_m),
    )
    if r_grig:
        alk_s, alk_m = r_grig[0][0]
        prot = _run_rxn("[O-:1]>>[O+0:1]", (alk_m,))
        if prot:
            alc = prot[0][0]
            mgbr_m = Chem.MolFromSmiles("[Mg+]Br")
            h3o_m = Chem.MolFromSmiles("[OH3+]")
            h2o_m = Chem.MolFromSmiles("O")
            steps = [
                _step_dict(
                    1, "Addition nucléophile du réactif de Grignard", "Addition sur C=O",
                    ["R–MgBr ──► C=O  |  C=O ──► O⁻ (formation liaison C–C)"],
                    "La liaison C–Mg fortement polarisée (δ⁻ sur C) attaque le carbone électrophile du carbonyle pour former un alcoolate de magnésium.",
                    [(sub_s, sub_m), (reag_s, reag_m)], [(alk_s, alk_m), ("[Mg+]Br", mgbr_m)], rds=True,
                ),
                _step_dict(
                    2, "Hydrolyse acide (H₃O⁺)", "Transfert de H⁺",
                    ["R₃C–O⁻ ──► H–OH₂⁺  |  H–O ──► H₂O"],
                    "Après ajout d'eau acidifiée (workup), l'alcoolate est protoné en alcool neutre.",
                    [(alk_s, alk_m), ("[OH3+]", h3o_m)], [alc, ("O", h2o_m)], rds=False,
                ),
            ]
            return {
                "mechanism_name": "Addition de Grignard sur carbonyle (2 étapes)",
                "family": "Addition nucléophile",
                "confidence": "high",
                "steps": steps,
                "final_products": _draw_species([alc]),
                "source": "Clayden 2e, Ch. 9",
            }

    r_cn = _run_rxn(
        "[CX3;H1,H0;!$(C(=O)[O,N,Cl,Br,I]):1]=[O:2].[C-:5]#[N:6]>>[C:1]([O-:2])[C+0:5]#[N:6]",
        (sub_m, reag_m),
    )
    if r_cn:
        alk_s, alk_m = r_cn[0][0]
        prot = _run_rxn("[O-:1]>>[O+0:1]", (alk_m,))
        if prot:
            cy = prot[0][0]
            h3o_m = Chem.MolFromSmiles("[OH3+]")
            h2o_m = Chem.MolFromSmiles("O")
            return {
                "mechanism_name": "Formation de cyanohydrine (addition sur C=O)",
                "family": "Addition nucléophile",
                "confidence": "high",
                "steps": [
                    _step_dict(
                        1, "Attaque nucléophile de l'ion cyanure", "Addition sur C=O",
                        ["⁻C≡N ──► C=O  |  C=O ──► O⁻"],
                        "L'ion cyanure attaque le carbonyle pour former une liaison C–C et un alcoolate intermédiaire.",
                        [(sub_s, sub_m), (reag_s, reag_m)], [(alk_s, alk_m)], rds=True,
                    ),
                    _step_dict(
                        2, "Protonation en cyanohydrine", "Transfert de H⁺",
                        ["R₂C(CN)–O⁻ ──► H–OH₂⁺  |  H–O ──► H₂O"],
                        "Protonation rapide de l'alcoolate donnant l'α-hydroxynitrile (cyanohydrine).",
                        [(alk_s, alk_m), ("[OH3+]", h3o_m)], [cy, ("O", h2o_m)], rds=False,
                    ),
                ],
                "final_products": _draw_species([cy]),
                "source": "Clayden 2e, Ch. 6",
            }
    return None


def _try_alkene_hx(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """Markovnikov electrophilic addition of HBr / HCl / HI to an alkene via carbocation."""
    if reag_m.GetNumHeavyAtoms() != 1:
        return None
    hal_atom = reag_m.GetAtomWithIdx(0)
    if hal_atom.GetAtomicNum() not in (17, 35, 53) or hal_atom.GetTotalNumHs() != 1:
        return None
    hal_sym = hal_atom.GetSymbol()

    cands = _run_rxn("[CX3:1]=[CX3:2]>>[C+0:1]-[C+:2]", (sub_m,))
    if not cands:
        return None

    def _carbocation_degree(mol) -> int:
        for a in mol.GetAtoms():
            if a.GetFormalCharge() == 1 and a.GetAtomicNum() == 6:
                return sum(1 for nb in a.GetNeighbors() if nb.GetAtomicNum() == 6)
        return 0

    cands.sort(key=lambda tup: _carbocation_degree(tup[0][1]), reverse=True)
    cat_s, cat_m = cands[0][0]
    x_minus_m = Chem.MolFromSmiles(f"[{hal_sym}-]")
    x_minus_s = Chem.MolToSmiles(x_minus_m, canonical=True)

    att = _run_rxn(f"[C+:1].[{hal_sym}-:2]>>[C+0:1][{hal_sym}+0:2]", (cat_m, x_minus_m))
    if not att:
        return None
    prod = att[0][0]

    deg = _carbocation_degree(cat_m)
    return {
        "mechanism_name": f"Addition électrophile de H{hal_sym} sur alcène (Markovnikov · 2 étapes)",
        "family": "Addition électrophile (AdE)",
        "confidence": "high",
        "steps": [
            _step_dict(
                1, f"Protonation régiosélective → carbocation {deg}° (Markovnikov)", "Protonation π",
                [f"C=C (π) ──► H–{hal_sym}  |  H–{hal_sym} ──► {hal_sym}⁻"],
                f"Étape cinétiquement déterminante : la liaison π capte H⁺ sur le carbone le moins substitué afin de générer le carbocation le plus stable (degré {deg}°, stabilisé par hyperconjugaison).",
                [(sub_s, sub_m), (reag_s, reag_m)], [(cat_s, cat_m), (x_minus_s, x_minus_m)], rds=True,
            ),
            _step_dict(
                2, f"Attaque nucléophile de l'ion {hal_sym}⁻", "Capture nucléophile",
                [f"{hal_sym}⁻ ──► C⁺ (formation de la liaison C–{hal_sym})"],
                f"L'ion halogénure {hal_sym}⁻ capture rapidement le carbocation plan pour fournir l'halogénoalcane Markovnikov.",
                [(cat_s, cat_m), (x_minus_s, x_minus_m)], [prod], rds=False,
            ),
        ],
        "final_products": _draw_species([prod]),
        "source": "Clayden 2e, Ch. 19 (Règle de Markovnikov)",
    }


def _try_epoxide_open(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """Nucleophilic ring-opening of epoxide (SN2 on less hindered carbon)."""
    r1 = None
    for nuc in ("O", "S", "C"):
        r1 = _run_rxn(
            f"[CX4:1]1[OX2:2][CX4:3]1.[{nuc}-:4]>>[C:1]([O-:2])[C:3][{nuc}+0:4]",
            (sub_m, reag_m),
        )
        if r1:
            break
    if not r1:
        return None
    alk_s, alk_m = r1[0][0]
    prot = _run_rxn("[O-:1]>>[O+0:1]", (alk_m,))
    if not prot:
        return None
    prod = prot[0][0]
    h2o_m = Chem.MolFromSmiles("O")
    oh_m = Chem.MolFromSmiles("[OH-]")
    return {
        "mechanism_name": "Ouverture nucléophile d'époxyde (milieu basique · 2 étapes)",
        "family": "Ouverture d'époxyde (SN2)",
        "confidence": "high",
        "steps": [
            _step_dict(
                1, "Attaque SN2 sur le cycle tendu (libération de tension)", "SN2",
                ["Nu⁻ ──► C(époxyde)  |  C–O ──► O⁻"],
                "En milieu basique/nucléophile, l'attaque s'effectue par voie SN2 sur le carbone le moins encombré de l'époxyde, ouvrant le cycle à 3 chaînons (~115 kJ/mol de tension).",
                [(sub_s, sub_m), (reag_s, reag_m)], [(alk_s, alk_m)], rds=True,
            ),
            _step_dict(
                2, "Protonation de l'alcoolate", "Transfert de H⁺",
                ["R–O⁻ ──► H₂O  |  H–O ──► HO⁻"],
                "Protonation par le solvant donnant le β-alcool substitué (stéréochimie anti).",
                [(alk_s, alk_m), ("O", h2o_m)], [prod, ("[OH-]", oh_m)], rds=False,
            ),
        ],
        "final_products": _draw_species([prod]),
        "source": "Clayden 2e, Ch. 15 & Ch. 32",
    }


def _try_acid_base(sub_s: str, sub_m, reag_s: str, reag_m) -> dict | None:
    """Direct Brønsted acid-base proton transfer (carboxylic acid + strong base)."""
    r = _run_rxn(
        "[CX3:1](=[O:2])[OX2H1:3].[O-:4]>>[C:1](=[O:2])[O-:3].[O+0:4]",
        (sub_m, reag_m),
    )
    if not r:
        return None
    return {
        "mechanism_name": "Transfert de proton acide–base (Brønsted)",
        "family": "Acide–Base",
        "confidence": "high",
        "steps": [
            _step_dict(
                1, "Déprotonation rapide de l'acide carboxylique", "Transfert de H⁺",
                ["B⁻ ──► H–OOC-R  |  H–O ──► RCOO⁻ (contrôlé par la diffusion)"],
                "Réaction acide-base quasi instantanée et fortement favorisée (ΔpKa ≈ 11 entre RCOOH et H₂O/ROH).",
                [(sub_s, sub_m), (reag_s, reag_m)], r[0], rds=True,
            )
        ],
        "final_products": _draw_species(r[0]),
        "source": "Clayden 2e, Ch. 8 (pKa et réactions acide-base)",
    }


def generate_mechanism(substrate_mol, substrate_smiles: str, reagent_smiles: str) -> dict:
    """Dynamically generate an elementary step-by-step organic mechanism for substrate + reagent."""
    reag_m = Chem.MolFromSmiles(reagent_smiles.strip())
    if reag_m is None:
        return {
            "prediction": no_prediction(
                f"invalid reagent SMILES: {reagent_smiles!r}",
                "Provide a valid reagent SMILES (e.g. [OH-], [C-]#N, N, CN, CCO, O, Br, C[Mg]Br, [O-]C(C)(C)C, O=[N+]=O, [BH4-]).",
            ),
            "confidence": "low",
        }
    reag_s = Chem.MolToSmiles(reag_m, canonical=True)
    sub_sites = analyze_reactive_sites(substrate_mol)
    reag_sites = analyze_reactive_sites(reag_m)

    pathways = [
        _try_snac,
        _try_epoxide_open,
        _try_acid_base,
        _try_hydride_red,
        _try_carbonyl_add,
        _try_aldol,
        _try_sear,
        _try_alkene_hx,
        _try_e2,
        _try_sn2,
        _try_sn1,
    ]
    for fn in pathways:
        result = fn(substrate_smiles, substrate_mol, reag_s, reag_m)
        if result is not None:
            result["substrate_smiles"] = substrate_smiles
            result["reagent_smiles"] = reag_s
            result["substrate_sites"] = sub_sites
            result["reagent_sites"] = reag_sites
            result["n_steps"] = len(result["steps"])
            result["energy_profile"] = _build_energy_profile(result["family"], result["steps"])
            result["method"] = "Analyse de sites réactifs (Nu / E⁺ / LG) + génération dynamique d'intermédiaires RDKit + profil ΔG‡"
            return result

    return {
        "substrate_smiles": substrate_smiles,
        "reagent_smiles": reag_s,
        "substrate_sites": sub_sites,
        "reagent_sites": reag_sites,
        "steps": [],
        "prediction": no_prediction(
            f"aucune voie mécanistique élémentaire compatible détectée entre {substrate_smiles} et {reag_s}",
            "11 familles couvertes dynamiquement : SN2, SN1, E2 (Zaitsev/Hofmann), SEAr (nitration/bromation · complexe σ), SNAc, Aldol, réduction NaBH₄, Grignard/CN⁻ sur C=O, AdE Markovnikov, ouverture d'époxyde et acide-base.",
        ),
        "confidence": "medium",
    }
