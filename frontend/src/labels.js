/** Bilingual (EN/FR) wording for analysis keys and typographic unit formatting. */
import { getLang } from "./i18n.js";

const PROPERTY_FR = {
  aromatic_rings: "Cycles aromatiques",
  exact_mass: "Masse exacte",
  formal_charge: "Charge formelle",
  formula: "Formule brute",
  fsp3: "Fraction sp³ (Fsp³)",
  hba: "Accepteurs de liaison H",
  hbd: "Donneurs de liaison H",
  heavy_atom_count: "Atomes autres que H",
  logp: "log P (estimé)",
  mol_weight: "Masse molaire",
  molar_refractivity: "Réfractivité molaire",
  qed: "Score QED",
  ring_count: "Cycles",
  rotatable_bonds: "Liaisons rotatives",
  tpsa: "Surface polaire (TPSA)",
};
const PROPERTY_EN = {
  aromatic_rings: "Aromatic rings",
  exact_mass: "Exact mass",
  formal_charge: "Formal charge",
  formula: "Molecular formula",
  fsp3: "Fsp³",
  hba: "H-bond acceptors",
  hbd: "H-bond donors",
  heavy_atom_count: "Heavy atoms",
  logp: "log P (est.)",
  mol_weight: "Molecular weight",
  molar_refractivity: "Molar refractivity",
  qed: "QED score",
  ring_count: "Rings",
  rotatable_bonds: "Rotatable bonds",
  tpsa: "Polar surface area (TPSA)",
};

export const PROPERTY = new Proxy(PROPERTY_FR, {
  get(_, prop) {
    return (getLang() === "en" ? PROPERTY_EN : PROPERTY_FR)[prop];
  },
});

const SUP_MAP = { "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", "+": "⁺", "-": "⁻" };

export const UNITS = {
  count: "",
  string: "",
  dimensionless: "",
  "0-1": "",
  "Å^2": "Å²",
  "cm^3/mol": "cm³/mol",
};

/** Format any raw unit string (e.g. cm^3/mol, s^-1, Å^2) into clean Unicode superscripts. */
export function formatUnit(raw) {
  if (raw == null) return "";
  if (Object.prototype.hasOwnProperty.call(UNITS, raw)) return UNITS[raw];
  return String(raw).replace(/\^([+-]?\d+)/g, (_, exp) =>
    [...exp].map((ch) => SUP_MAP[ch] || ch).join("")
  );
}

const GROUP_FR = {
  "carboxylic acid": "acide carboxylique", ester: "ester", "aromatic ring": "cycle aromatique",
  alcohol: "alcool", "primary alcohol": "alcool primaire", "secondary alcohol": "alcool secondaire",
  "tertiary alcohol": "alcool tertiaire", aldehyde: "aldéhyde", ketone: "cétone", amine: "amine",
  "primary amine": "amine primaire", "secondary amine": "amine secondaire", "tertiary amine": "amine tertiaire",
  amide: "amide", alkene: "alcène", alkyne: "alcyne", ether: "éther", phenol: "phénol",
  nitrile: "nitrile", nitro: "groupe nitro", halide: "halogénure", "alkyl halide": "halogénoalcane",
};

export const GROUP = new Proxy(GROUP_FR, {
  get(_, prop) {
    if (getLang() === "en") return typeof prop === "string" ? prop : undefined;
    return GROUP_FR[prop];
  },
});
