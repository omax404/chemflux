import { test } from "node:test";
import assert from "node:assert/strict";
import { chem, conditions } from "./src/chem.js";

test("formulas and charges", () => {
  const cases = { H2SO4: "H₂SO₄", "Pb(NO3)2": "Pb(NO₃)₂", "Ca3(PO4)2": "Ca₃(PO₄)₂", "Na+(aq)": "Na⁺(aq)",
    "SO4(2-)(aq)": "SO₄²⁻(aq)", "Ba2+": "Ba²⁺", "NO3-": "NO₃⁻", "Fe3+": "Fe³⁺", "CH3COO-": "CH₃COO⁻", "OH-": "OH⁻",
    "H+/H2": "H⁺/H₂", "CH4(g) + 2 O2(g) -> CO2(g)": "CH₄(g) + 2 O₂(g) → CO₂(g)",
    "Zn2+(aq) + 2 e- -> Zn(s)": "Zn²⁺(aq) + 2 e⁻ → Zn(s)" };
  for (const [input, want] of Object.entries(cases)) assert.equal(chem(input), want, input);
});
test("reagent conditions", () => {
  assert.equal(conditions("MeOH H2SO4 cat."), "MeOH H₂SO₄ cat.");
  assert.equal(conditions("NH3 then heat"), "NH₃ puis Δ");
  assert.equal(conditions("H2 Pd-C"), "H₂ Pd/C");
});
