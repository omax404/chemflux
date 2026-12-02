/** Functional-group tests from the course guide. The alkyne and aromatic amine
 *  entries carry corrections to the guide. Tube colours are illustrative. */
const clear = "#e8f0f4";
export const TESTS = [
  { name: "Alcène (C=C)", reagent: "eau de brome", before: "#e8912d", after: clear, seen: "Décoloration : orange → incolore.",
    equation: "CH₂=CH₂ + Br₂ → CH₂Br–CH₂Br", note: "Br₂ est toxique et corrosif." },
  { name: "Alcyne vrai (H–C≡C–)", reagent: "chlorure de cuivre(I) ammoniacal", before: clear, after: clear, solid: "#a4462a", seen: "Précipité rouille.",
    equation: "HC≡CH + 2 [Cu(NH₃)₄]⁺ + 2 Cl⁻ → CuC≡CCu↓ + 2 NH₄⁺ + 2 Cl⁻ + 6 NH₃",
    note: "Précision : seuls les alcynes à H terminal réagissent. Les acétylures de cuivre secs sont explosifs." },
  { name: "Alcool (R–OH)", reagent: "potasse alcoolique puis CS₂", before: clear, after: "#f4eda3", seen: "Composé jaune pâle.",
    equation: "R–OH + KOH → R–OK + H₂O ; R–OK + CS₂ → RO–CS–SK", note: "CS₂ est toxique et très inflammable." },
  { name: "Acide carboxylique (R–COOH)", reagent: "hydrogénocarbonate de sodium", before: clear, after: clear, gas: true, seen: "Effervescence : le CO₂ trouble l'eau de chaux.",
    equation: "R–COOH + HCO₃⁻ → R–COO⁻ + H₂O + CO₂↑" },
  { name: "Amine aromatique (aniline)", reagent: "eau de brome", before: "#e8912d", after: clear, solid: "#fafafa", seen: "Précipité blanc.",
    equation: "C₆H₅NH₂ + 3 Br₂ → C₆H₂Br₃NH₂↓ + 3 HBr",
    note: "Correction du guide : le précipité est la 2,4,6-tribromoaniline, pas un sel d'anilinium. L'aniline est toxique." },
];
