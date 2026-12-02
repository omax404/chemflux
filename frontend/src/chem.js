/** Plain-text chemistry to typeset notation: H2SO4 -> H₂SO₄, SO4(2-) -> SO₄²⁻.
 *  For formulas and reagent strings only, never for numbers or SMILES. */
const SUB = "₀₁₂₃₄₅₆₇₈₉";
const SUP = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹", "+": "⁺", "-": "⁻" };
const up = (s) => [...s].map((c) => SUP[c]).join("");
const down = (s) => [...s].map((c) => SUB[c]).join("");

export function chem(text) {
  return String(text ?? "")
    .replace(/<->|<=>/g, "⇌").replace(/->/g, "→")
    .replace(/\be-(?![A-Za-z])/g, "e⁻")
    // bracketed charge: SO4(2-)
    .replace(/\((\d?[+-])\)/g, (_, c) => up(c))
    // charge with magnitude on a lone element: Ba2+, Fe3+
    .replace(/(?<![A-Za-z0-9)])([A-Z][a-z]?)([2-4][+-])(?![A-Za-z0-9])/g, (_, el, c) => el + up(c))
    // atom counts: digits after a letter or closing bracket
    .replace(/(?<=[A-Za-z)\]])\d+/g, down)
    // single charge glued to a formula: Na+, NO₃-
    .replace(/(?<=[A-Za-z₀-₉)\]])([+-])(?=$|[\s,;:()\/\]])/g, (c) => up(c));
}

/** Reagent strings from data/reactions.csv, typeset in French. */
export const conditions = (text) => chem(String(text ?? "")
  .replace(/\bheat\b/g, "Δ").replace(/\bthen\b/g, "puis").replace(/\bor\b/g, "ou"))
  .replace("Pd-C", "Pd/C");

/** French titles for the reaction rules. */
export const RULE_TITLES = {
  primary_alcohol_oxidation: "Oxydation d'un alcool primaire en aldéhyde",
  secondary_alcohol_oxidation: "Oxydation d'un alcool secondaire en cétone",
  aldehyde_oxidation: "Oxydation d'un aldéhyde en acide",
  carboxylic_acid_esterification: "Estérification de Fischer",
  carboxylic_acid_amidation: "Formation d'un amide",
  carboxylic_acid_acyl_chloride: "Formation d'un chlorure d'acyle",
  carboxylic_acid_deprotonation: "Formation d'un carboxylate",
  methyl_ester_saponification: "Saponification",
  aromatic_nitration: "Nitration aromatique",
  aromatic_chlorination: "Chloration aromatique",
  aromatic_bromination: "Bromation aromatique",
  alkene_bromination: "Bromation d'un alcène",
  alkene_hydrogenation: "Hydrogénation d'un alcène",
  ketone_reduction: "Réduction d'une cétone",
  aldehyde_reduction: "Réduction d'un aldéhyde",
  alcohol_dehydration: "Déshydratation d'un alcool",
};
