/** Interactive aqueous lab bench. All chemistry comes from /api/lab; this file
 *  only tracks what was added and draws it. */
import { api } from "./api.js";
import { lineChart } from "./charts.js";
import { SPECIES, TITRANTS, INDICATORS, PRECIPITATE_COLORS, HEAT, STRONG, WEAK_ACIDS } from "./catalog.js";
import { chem } from "./chem.js";
import { ROOM_C, strongWater, nextTemperature } from "./heat.js";
import { getLang } from "./i18n.js";
import { animateNumber, toast } from "./ui-fx.js";

const CAPACITY_ML = 250, BURETTE_ML = 50, PH_TICKS = 28;
const $ = (id) => document.getElementById(id);
const en = () => getLang() === "en";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const weakWithBase = (moles) => WEAK_ACIDS.some((id) => moles[id]) &&
  Object.keys(moles).some((id) => STRONG[id]?.oh);
const degrees = (t) => (Number.isFinite(t) ? `${t.toFixed(1)} °C` : (en() ? "no estimate" : "pas d'estimation"));
const empty = () => ({ moles: {}, ml: 0, used: 0, left: BURETTE_ML, temp: ROOM_C, curve: [], log: [], state: null });
let bench = empty(), past = [], busy = false;

const options = (list) => list.map(([v, t]) => `<option value="${esc(v)}">${esc(chem(t))}</option>`).join("");
const value = (id, label, max) => {
  const n = Number($(id).value);
  if (!Number.isFinite(n) || n <= 0 || n > max) {
    throw { error: en() ? `${label}: enter a value between 0 and ${max}` : `${label} : valeur entre 0 et ${max}` };
  }
  return n;
};

/** Add `ml` of a solution (species null = water). Commits only if the engine accepts it. */
async function add(species, molarity, ml, fromBurette) {
  if (bench.ml + ml > CAPACITY_ML + 1e-9) {
    throw { error: en() ? `Beaker capacity is ${CAPACITY_ML} mL max` : `Le bécher contient au maximum ${CAPACITY_ML} mL` };
  }
  if (fromBurette && ml > bench.left + 1e-9) {
    throw {
      error: en() ? "Not enough titrant in burette" : "Pas assez de titrant dans la burette",
      hint: en() ? "Add less or refill the burette" : "Versez moins ou remplissez-la",
    };
  }
  const next = structuredClone(bench);
  next.ml = Number((next.ml + ml).toFixed(4));
  if (species) next.moles[species] = (next.moles[species] || 0) + (molarity * ml) / 1000;
  const contents = Object.entries(next.moles).map(([s, moles]) => ({ species: s, moles }));
  next.state = await api("/api/lab", { params: { mode: "state", volume_l: next.ml / 1000, contents } });
  const ph = next.state.ph.ph;
  next.temp = nextTemperature({ oldMl: bench.ml, oldC: bench.temp, addMl: ml, constants: HEAT,
    newWaterMol: strongWater(next.moles, STRONG) - strongWater(bench.moles, STRONG) });
  if (weakWithBase(next.moles)) next.temp = NaN;
  if (fromBurette) {
    if (!next.curve.length && bench.state) next.curve.push([0, bench.state.ph.ph]);
    next.used = Number((next.used + ml).toFixed(4));
    next.left = Number((next.left - ml).toFixed(4));
    next.curve.push([next.used, ph]);
  } else { next.used = 0; next.curve = []; }
  next.log.push({
    what: species ? `${species} ${molarity} mol/L` : (en() ? "water" : "eau"),
    ml,
    from: fromBurette ? "burette" : (en() ? "flask" : "flacon"),
    total: next.ml,
    ph,
    temp: next.temp,
  });
  past.push(bench);
  bench = next;
}

async function act(work) {
  if (busy) return;
  busy = true;
  $("bench-error").classList.add("hidden");
  try { await work(); } catch (err) {
    $("bench-error").textContent = [err.error || err.message || (en() ? "An error occurred" : "Une erreur est survenue"), err.hint].filter(Boolean).join(". ");
    $("bench-error").classList.remove("hidden");
  } finally { busy = false; draw(); }
}

function mix(a, b, t) {
  const p = (h, i) => parseInt(h.slice(1 + i * 2, 3 + i * 2), 16);
  return `rgb(${[0, 1, 2].map((i) => Math.round(p(a, i) + (p(b, i) - p(a, i)) * t)).join(",")})`;
}

function liquid() {
  const chosen = INDICATORS.find((i) => i.indicator === $("bench-indicator").value);
  const ph = bench.state?.ph.ph;
  if (!chosen || ph === undefined) return { color: "#d6e9f5", text: chosen ? "" : (en() ? "No indicator" : "Sans indicateur") };
  const t = Math.min(1, Math.max(0, (ph - chosen.low) / (chosen.high - chosen.low)));
  const text = t === 0 ? chosen.acid_name : t === 1 ? chosen.base_name : (en() ? "transition" : "virage");
  return { color: mix(chosen.acid_color, chosen.base_color, t), text: `${chosen.indicator}: ${text}` };
}

function beaker() {
  const { color } = liquid();
  const height = (bench.ml / CAPACITY_ML) * 200, top = 360 - height;
  const solids = bench.state?.precipitates || [];
  let y = 360;
  const unknownColor = en() ? "color unsourced" : "couleur non sourcée";
  const sediment = solids.map((s) => {
    const info = PRECIPITATE_COLORS[s.precipitate];
    const size = Math.min(26, 6 + Math.log10(1 + s.moles_precipitated * 1e5) * 6);
    y -= size;
    return `<rect x="73" y="${y}" width="154" height="${size}" fill="${info ? info.hex : "#9a9597"}" stroke="#8b8487" stroke-width="0.6"><title>${esc(chem(s.precipitate))}: ${info ? esc(info.color_name) : unknownColor}</title></rect>`;
  }).join("");
  const marks = [50, 100, 150, 200, 250].map((ml) => {
    const line = 360 - (ml / CAPACITY_ML) * 200;
    return `<line x1="202" x2="228" y1="${line}" y2="${line}" class="mark"/><text x="197" y="${line + 4}" text-anchor="end">${ml}</text>`;
  }).join("");
  const left = bench.left;
  const fill = (left / BURETTE_ML) * 105;
  const aria = en() ? `Beaker containing ${bench.ml} mL under burette` : `Bécher contenant ${bench.ml} mL sous une burette`;
  return `<svg viewBox="0 0 300 380" class="glass" role="img" aria-label="${aria}">
    <rect x="141" y="8" width="18" height="109" class="outline"/><rect x="143" y="${115 - fill}" width="14" height="${fill}" fill="#d6e9f5"/>
    <path d="M144 117h12l-4 14h-4z" class="outline"/><text x="168" y="22">burette ${left.toFixed(2)} mL</text>
    ${height ? `<rect x="72" y="${top}" width="156" height="${height}" fill="${color}" opacity="0.82"/>` : ""}
    ${sediment}${marks}<path class="outline" d="M60 140h12v220q0 8 8 8h140q8 0 8-8V140h12"/></svg>`;
}

function renderPhTicks(ph) {
  const el = $("bench-ph-bars");
  if (!el) return;
  const active = Number.isFinite(ph) ? Math.max(0, Math.min(PH_TICKS, Math.round((ph / 14) * PH_TICKS))) : 0;
  el.innerHTML = Array.from({ length: PH_TICKS }, (_, i) =>
    `<span class="cf-tick${i < active ? " on" : ""}"></span>`).join("");
}

function draw() {
  const s = bench.state;
  const isEn = en();
  const ph = s ? s.ph.ph : NaN;
  $("bench-glass").innerHTML = beaker();
  $("bench-indicator-text").textContent = liquid().text;
  animateNumber($("bench-ph"), ph, { decimals: 2 });
  renderPhTicks(ph);
  $("bench-volume").textContent = `${bench.ml.toFixed(2)} mL`;
  if (Number.isFinite(bench.temp)) {
    animateNumber($("bench-temp"), bench.temp, { decimals: 1, suffix: " °C" });
  } else {
    $("bench-temp").textContent = degrees(bench.temp);
  }
  $("bench-heat-note").classList.toggle("hidden", Number.isFinite(bench.temp));
  $("bench-undo").disabled = !past.length;
  const solids = s?.precipitates || [];
  const unknownColor = isEn ? "color unsourced" : "couleur non sourcée";
  $("bench-solids").innerHTML = solids.length ? solids.map((p) =>
    `<div><b>${esc(chem(p.precipitate))}</b> ${esc(PRECIPITATE_COLORS[p.precipitate]?.color_name || unknownColor)}, ${(p.moles_precipitated * 1000).toPrecision(3)} mmol</div>`).join("")
    : `<div class="muted-line">${isEn ? "No precipitate" : "Aucun précipité"}</div>`;
  $("bench-ions").innerHTML = s ? `<table><tbody>${Object.entries(s.ions_M).map(([ion, c]) =>
    `<tr><td>${esc(chem(ion))}</td><td class="v">${esc(c)} <span class="unit">mol/L</span></td></tr>`).join("")}</tbody></table>` : "";
  $("bench-curve").innerHTML = bench.curve.length > 1 ? lineChart({
    title: isEn ? "pH during burette additions" : "pH pendant les ajouts à la burette",
    xLabel: isEn ? "Volume added (mL)" : "Volume versé (mL)",
    yLabel: "pH",
    yDomain: [0, 14],
    series: [{ points: bench.curve, line: true }],
  }) : "";
  $("bench-log").innerHTML = bench.log.slice().reverse().map((e) =>
    `<li>${esc(e.ml)} mL ${esc(chem(e.what))} (${e.from}) &rarr; ${e.total} mL, pH ${e.ph.toFixed(2)}, ${degrees(e.temp)}</li>`).join("");
}

function exportCsv() {
  const rows = [["step", "added", "volume_mL", "source", "total_mL", "pH", "estimated_temp_C"],
    ...bench.log.map((e, i) => [i + 1, e.what, e.ml, e.from, e.total, e.ph, Number.isFinite(e.temp) ? e.temp.toFixed(2) : ""])];
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([rows.map((r) => r.join(",")).join("\n")], { type: "text/csv" }));
  link.download = "chemflux-lab-log.csv";
  link.click();
  URL.revokeObjectURL(link.href);
}

export function showBench(visible) {
  $("bench").classList.toggle("hidden", !visible);
  document.querySelector("main").classList.toggle("bench-open", visible);
  document.querySelectorAll("#sidebar button").forEach((b) => b.classList.toggle("active", visible && b.id === "btn-bench"));
}

function populateIndicators() {
  const sel = $("bench-indicator");
  const cur = sel.value;
  sel.innerHTML = `<option value="">${en() ? "None" : "Aucun"}</option>` +
    options(INDICATORS.map((i) => [i.indicator, `${i.indicator} (pH ${i.low}–${i.high})`]));
  sel.value = cur;
}

export function initBench() {
  $("bench-species").innerHTML = options(SPECIES);
  $("bench-titrant").innerHTML = options(TITRANTS);
  $("bench-titrant").value = "NaOH";
  populateIndicators();
  $("sidebar").addEventListener("click", (ev) => {
    const button = ev.target.closest("button");
    if (button) showBench(button.id === "btn-bench");
  });
  $("bench-indicator").addEventListener("change", draw);
  $("bench-pour").addEventListener("click", () => act(() => add($("bench-species").value,
    value("bench-molarity", "Concentration (mol/L)", 18), value("bench-ml", "Volume (mL)", CAPACITY_ML), false)));
  $("bench-water").addEventListener("click", () => act(async () => {
    if (!bench.ml) throw { error: en() ? "Pour a solution first" : "Versez d'abord une solution" };
    await add(null, 0, value("bench-ml", "Volume (mL)", CAPACITY_ML), false);
  }));
  document.querySelectorAll("[data-drop]").forEach((button) => button.addEventListener("click", () => act(async () => {
    if (!bench.ml) throw { error: en() ? "Pour a solution into the beaker first" : "Versez d'abord une solution dans le bécher" };
    await add($("bench-titrant").value, value("bench-titrant-m", en() ? "Titrant concentration" : "Concentration du titrant", 18), Number(button.dataset.drop), true);
  })));
  $("bench-titrant").addEventListener("change", () => { bench.used = 0; bench.left = BURETTE_ML; bench.curve = []; draw(); });
  $("bench-refill").addEventListener("click", () => {
    bench.left = BURETTE_ML;
    draw();
    toast(en() ? "Burette refilled (50 mL)" : "Burette remplie (50 mL)", "good", 1800);
  });
  $("bench-undo").addEventListener("click", () => { if (!busy && past.length) { bench = past.pop(); draw(); } });
  $("bench-reset").addEventListener("click", () => { if (!busy) { bench = empty(); past = []; draw(); } });
  $("bench-export").addEventListener("click", exportCsv);
  window.addEventListener("chemflux-lang-change", () => { populateIndicators(); draw(); });
  draw();

  /* #tool=bench&demo=precipitate|titration */
  const link = new URLSearchParams(location.hash.slice(1));
  if (link.get("tool") !== "bench") return;
  showBench(true);
  if (link.get("demo") === "precipitate") {
    act(async () => { await add("AgNO3", 0.1, 40, false); await add("KI", 0.1, 40, false); });
  } else if (link.get("demo") === "titration") {
    $("bench-indicator").value = "Phenolphthalein";
    act(async () => {
      await add("CH3COOH", 0.1, 25, false);
      for (const ml of [5, 5, 5, 5, 4, 0.5, 0.45, 0.05, 0.05, 0.45, 1]) await add("NaOH", 0.1, ml, true);
    });
  }
}
