/** Dropdown choices, bundled at build time from the same data/*.csv the engine reads. */
import speciesCsv from "../../data/species.csv?raw";
import solubilityCsv from "../../data/solubility.csv?raw";
import potentialsCsv from "../../data/potentials.csv?raw";
import moleculesCsv from "../../data/molecules.csv?raw";
import thermoCsv from "../../data/thermo.csv?raw";
import indicatorsCsv from "../../data/indicators.csv?raw";
import heatCsv from "../../data/heat.csv?raw";
import precipitateCsv from "../../data/precipitate_colors.csv?raw";

export function parseCsv(text) {
  const rows = [[]];
  let cell = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { rows.at(-1).push(cell); cell = ""; }
    else if (c === "\n") { rows.at(-1).push(cell); cell = ""; rows.push([]); }
    else if (c !== "\r") cell += c;
  }
  if (cell || rows.at(-1).length) rows.at(-1).push(cell);
  const [header, ...body] = rows;
  return body.filter((r) => r[0]?.trim()).map((r) =>
    Object.fromEntries(header.map((h, i) => [h.trim(), (r[i] ?? "").trim()])));
}

const species = parseCsv(speciesCsv);
const FR = {"hydrochloric acid": "acide chlorhydrique", "nitric acid": "acide nitrique", "sulfuric acid": "acide sulfurique", "sodium hydroxide": "hydroxyde de sodium", "potassium hydroxide": "hydroxyde de potassium", "acetic acid": "acide acétique", "sodium chloride": "chlorure de sodium", "potassium nitrate": "nitrate de potassium", "sodium acetate": "acétate de sodium", "silver nitrate": "nitrate d'argent", "barium chloride": "chlorure de baryum", "calcium chloride": "chlorure de calcium", "lead(II) nitrate": "nitrate de plomb(II)", "sodium sulfate": "sulfate de sodium", "potassium iodide": "iodure de potassium", "potassium bromide": "bromure de potassium", "iron(III) chloride": "chlorure de fer(III)", "magnesium chloride": "chlorure de magnésium", "sodium fluoride": "fluorure de sodium", "sodium carbonate": "carbonate de sodium"};
const pair = (s) => [s.species, `${s.species} (${FR[s.name] || s.name})`];

export const SPECIES = species.map(pair);
export const TITRANTS = species.filter((s) => /^strong_(acid|base)$/.test(s.kind)).map(pair);
export const COMPOUNDS = parseCsv(solubilityCsv).map((r) => r.compound);
export const COUPLES = parseCsv(potentialsCsv).map((r) => r.couple);
export const MOLECULES = parseCsv(moleculesCsv).map((r) => ({ name: r.name, smiles: r.smiles }));
export const THERMO_IDS = parseCsv(thermoCsv).map((r) => r.species);
export const INDICATORS = parseCsv(indicatorsCsv).map((r) => ({ ...r, low: Number(r.low), high: Number(r.high) }));
export const PRECIPITATE_COLORS = Object.fromEntries(parseCsv(precipitateCsv).map((r) => [r.compound, r]));
export const HEAT = Object.fromEntries(parseCsv(heatCsv).map((r) => [r.key, Number(r.value)]));
/** H+ / OH- released per formula unit by strong acids and bases. */
export const STRONG = Object.fromEntries(species.filter((s) => /^strong_(acid|base)$/.test(s.kind)).map((s) => {
  const count = (ion) => Number(s.dissociates_into.split(",").map((p) => p.trim())
    .find((p) => p.startsWith(`${ion}:`))?.split(":").pop() || 0);
  return [s.species, { h: count("H+(aq)"), oh: count("OH-(aq)") }];
}));
export const WEAK_ACIDS = species.filter((s) => s.kind === "weak_acid").map((s) => s.species);
