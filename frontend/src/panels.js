/** Shared UI helpers + Stoich, Thermo, Equilibrium, Lab, Kinetics, Notebook, Learn (v0.8.0). */
import { api } from "./api.js";
import { chem } from "./chem.js";
import { PROPERTY, formatUnit } from "./labels.js";
import { getLang } from "./i18n.js";
import { lineChart, barChart, fitLine } from "./charts.js";
import { SPECIES, TITRANTS, COMPOUNDS, COUPLES, THERMO_IDS } from "./catalog.js";
import { titrationConsoleHtml, bindTitrationConsole } from "./titration-ui.js";

const $ = (id) => document.getElementById(id);

export function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

export function badge(c) {
  const en = getLang() === "en";
  const levels = en
    ? { high: "High", medium: "Medium", low: "Low" }
    : { high: "Élevée", medium: "Moyenne", low: "Faible" };
  const label = levels[c] || c;
  return `<span class="badge ${escapeHtml(c)}">${escapeHtml(label)}</span>`;
}

function pill(text, tone = "info") {
  return `<span class="pill ${escapeHtml(tone)}">${escapeHtml(text)}</span>`;
}

export function showError(err) {
  const banner = $("error-banner");
  banner.classList.remove("hidden");
  banner.innerHTML =
    `<span class="code">${escapeHtml(err.code || "ERREUR")}</span> ` +
    `${escapeHtml(err.error || err.message || "erreur inconnue")}` +
    (err.hint ? `<div class="hint">${escapeHtml(err.hint)}</div>` : "");
}

export function clearError() {
  $("error-banner").classList.add("hidden");
}

/** Show a result card and keep it in the "Recent results" strip. */
export function showResult(html, label) {
  $("results").innerHTML = html;
  if (!label) return;
  const list = $("history-list");
  list.closest(".history").classList.remove("hidden");
  const card = document.createElement("button");
  card.type = "button";
  card.className = "history-card";
  card.innerHTML = `<b>${escapeHtml(label)}</b><span>${new Date().toLocaleTimeString("fr-FR")}</span>`;
  card.addEventListener("click", () => {
    selectTool(null, label);
    $("results").innerHTML = html;
  });
  list.prepend(card);
  while (list.children.length > 8) list.lastChild.remove();
}

/** Reset the inspector for a newly chosen tool. */
export function selectTool(buttonId, title) {
  clearError();
  document.querySelectorAll("#sidebar button").forEach((b) =>
    b.classList.toggle("active", b.id === buttonId));
  $("tool-title").textContent = title;
  $("tool-form").innerHTML = "";
  $("results").innerHTML = "";
}

/** Inline form with loading skeleton. fields: [{name, label, value, options?}] */
export function openForm(fields, submitLabel, onSubmit) {
  const form = document.createElement("form");
  form.className = "form";
  form.innerHTML = fields.map((f) => {
    const control = f.options
      ? `<select name="${f.name}">${f.options.map((o) => {
          const [value, text] = Array.isArray(o) ? o : [o, o];
          return `<option value="${escapeHtml(value)}"${value === f.value ? " selected" : ""}>${escapeHtml(chem(text))}</option>`;
        }).join("")}</select>`
      : `<input name="${f.name}" value="${escapeHtml(f.value)}" />`;
    return `<label data-field="${f.name}">${escapeHtml(f.label)}${control}</label>`;
  }).join("") + `<button type="submit" class="primary">${escapeHtml(submitLabel)}</button>`;
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    clearError();
    $("results").innerHTML = '<div class="loading-bar" role="status" aria-label="Calcul en cours"></div>';
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
      await onSubmit(Object.fromEntries(new FormData(form)));
    } catch (err) {
      $("results").innerHTML = "";
      showError(err);
    } finally {
      button.disabled = false;
    }
  });
  $("tool-form").replaceChildren(form);
  return form;
}

export function number(text, label) {
  const en = getLang() === "en";
  const n = Number(String(text).trim().replace(",", "."));
  if (!String(text).trim() || !Number.isFinite(n)) {
    throw {
      code: "UI",
      error: en ? `${label}: number expected` : `${label} : nombre attendu`,
      hint: en ? "Use a decimal point, e.g. 0.1" : "Utilisez un point décimal, ex. 0.1",
    };
  }
  return n;
}

function parseKeyValues(text, label) {
  const en = getLang() === "en";
  const out = {};
  for (const part of String(text || "").split(",")) {
    const trimmed = part.trim();
    if (!trimmed) continue;
    const sep = trimmed.includes("=") ? "=" : ":";
    const idx = trimmed.indexOf(sep);
    if (idx < 1) {
      throw {
        code: "UI",
        error: en ? `${label}: expected species=value` : `${label} : format attendu espèce=valeur`,
        hint: en ? "Example: A(g)=1, B(g)=1, C(g)=0" : "Exemple : A(g)=1, B(g)=1, C(g)=0",
      };
    }
    const key = trimmed.slice(0, idx).trim();
    const val = number(trimmed.slice(idx + 1), key);
    out[key] = val;
  }
  if (!Object.keys(out).length) {
    throw {
      code: "UI",
      error: en ? `${label}: at least one species=value pair required` : `${label} : au moins une paire espèce=valeur requise`,
      hint: en ? "Example: Fe=10, O2=5" : "Exemple : Fe=10, O2=5",
    };
  }
  return out;
}

export function envelopeTable(env) {
  const prettyKey = (k) => PROPERTY[k] || (k.charAt(0).toUpperCase() + k.slice(1).replace(/_/g, " "));
  return `<table class="prop-table"><tbody>${Object.entries(env).map(([k, e]) => {
    const unit = formatUnit(e.units);
    const val = k === "formula" ? chem(e.value) : (e.value ?? "—");
    return `<tr><td class="k">${escapeHtml(prettyKey(k))}</td>` +
      `<td class="v">${escapeHtml(val)}${unit ? ` <span class="unit">${escapeHtml(unit)}</span>` : ""}</td>` +
      `<td class="b-cell">${badge(e.confidence)}</td></tr>`;
  }).join("")}</tbody></table>`;
}

export function learnButton(topic) {
  return `<button type="button" class="learn-btn" data-learn="${escapeHtml(topic)}">${getLang() === "en" ? "Method" : "Méthode de calcul"}</button>`;
}

const LABELS_FR = {
  h_aq_M: "[H⁺] (mol/L)",
  ph_exact: "pH exact (bilan de charges)",
  buffer_capacity_M: "Pouvoir tampon β (mol/L)",
  molar_solubility_M: "Solubilité molaire (mol/L)",
  ksp: "Ks (25 °C)",
  E0_cell_V: "E° pile (V)",
  E_cell_V: "E pile (V)",
  dG_kJ_mol: "ΔG (kJ/mol)",
  n_electrons: "Électrons échangés (n)",
  temperature_K: "Température (K)",
  Q: "Quotient réactionnel Q",
  Q_initial: "Q initial",
  direction: "Sens d'évolution",
  extent: "Avancement ξ (mol/L)",
  method: "Méthode",
  source: "Source",
};
const LABELS_EN = {
  h_aq_M: "[H⁺] (mol/L)",
  ph_exact: "Exact pH (charge balance)",
  buffer_capacity_M: "Buffer capacity β (mol/L)",
  molar_solubility_M: "Molar solubility (mol/L)",
  ksp: "Ksp (25 °C)",
  E0_cell_V: "E° cell (V)",
  E_cell_V: "E cell (V)",
  dG_kJ_mol: "ΔG (kJ/mol)",
  n_electrons: "Electrons transferred (n)",
  temperature_K: "Temperature (K)",
  Q: "Reaction quotient Q",
  Q_initial: "Initial Q",
  direction: "Direction",
  extent: "Extent ξ (mol/L)",
  method: "Method",
  source: "Source",
};
const labelFor = (key) => (getLang() === "en" ? LABELS_EN : LABELS_FR)[key] ||
  key.charAt(0).toUpperCase() + key.slice(1).replace(/_/g, " ");

/** Readable key/value view of any equilibrium response. */
function dataView(data) {
  const en = getLang() === "en";
  const formatVal = (k, v) => {
    if (k === "direction") {
      return (en
        ? { forward: "forward", reverse: "reverse", "at equilibrium": "at equilibrium" }
        : { forward: "direct", reverse: "inverse", "at equilibrium": "à l'équilibre" })[v] || v;
    }
    if (k === "spontaneous") return v ? pill(en ? "Spontaneous" : "Spontanée", "good") : pill(en ? "Non-spontaneous" : "Non spontanée", "warn");
    if (v !== null && typeof v === "object") {
      return Object.entries(v).map(([sk, sv]) => `${escapeHtml(chem(sk))}: ${escapeHtml(sv)}`).join(", ");
    }
    return escapeHtml(v);
  };
  const hero = data.ph !== undefined && typeof data.ph !== "object"
    ? `<div class="k">pH</div><div class="hero">${escapeHtml(data.ph)}</div>`
    : (data.E_cell_V !== undefined
      ? `<div class="k">${en ? "Cell potential" : "Force électromotrice"}</div><div class="hero">${escapeHtml(data.E_cell_V)} V</div>`
      : "");
  const skip = new Set(["mode", "method", "source", "confidence", "speciation_curves", "pkas",
    ...(data.ph !== undefined ? ["ph"] : []),
    ...(data.E_cell_V !== undefined ? ["E_cell_V"] : [])]);
  const rows = Object.entries(data).filter(([k]) => !skip.has(k)).map(([k, v]) =>
    `<tr><td class="k">${escapeHtml(labelFor(k))}</td><td class="v">${formatVal(k, v)}</td></tr>`).join("");
  return hero + `<table><tbody>${rows}</tbody></table>` +
    (data.confidence ? `<div class="src">${badge(data.confidence)}</div>` : "") +
    ["method", "source"].filter((k) => data[k]).map((k) =>
      `<div class="src">${labelFor(k)}: ${escapeHtml(data[k])}</div>`).join("");
}

/* ----------------------------------------------------------- stoichiometry */
const STOICH_FIELDS = {
  balance: ["equation"],
  molar_mass: ["formula"],
  limiting: ["equation", "amounts"],
};

function stoichTool() {
  selectTool("btn-stoich", getLang() === "en" ? "Stoichiometry" : "Stœchiométrie");
  const form = openForm([
    { name: "mode", label: "Mode", value: "balance", options: [
      ["balance", "Équilibrer une équation"],
      ["molar_mass", "Masse molaire & composition"],
      ["limiting", "Réactif limitant & rendement théorique"],
    ] },
    { name: "equation", label: "Équation (supporte redox & charges)", value: "KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2" },
    { name: "formula", label: "Formule chimique (hydrates acceptés)", value: "CuSO4.5H2O" },
    { name: "amounts", label: "Masses initiales en g (espèce=masse)", value: "Fe=10, O2=5" },
  ], "Calculer", async (v) => {
    if (v.mode === "balance") {
      const data = await api("/api/stoich", { params: { mode: "balance", equation: v.equation } });
      showResult(`<div class="card"><h3>Équation équilibrée</h3>
        <p class="tp-eq">${escapeHtml(chem(data.balanced_equation))}</p>
        <div class="groups">
          ${pill(`${data.elements_conserved.length} éléments conservés`, "good")}
          ${data.charge_conserved ? pill("Charges conservées", "good") : ""}
          ${badge(data.confidence)}
        </div>
        <table><thead><tr><th class="k">Espèce</th><th class="k">Rôle</th><th class="k">Coeff.</th><th class="k">M (g/mol)</th></tr></thead>
        <tbody>${data.species.map((s) =>
          `<tr><td class="v">${escapeHtml(chem(s.species))}</td><td class="k">${s.side === "reactant" ? "Réactif" : "Produit"}</td>` +
          `<td class="v">${escapeHtml(s.coefficient)}</td><td class="v">${escapeHtml(s.molar_mass_g_mol)}</td></tr>`
        ).join("")}</tbody></table>
        <div class="src">${escapeHtml(data.method)}</div></div>`, "Équilibrage");
    } else if (v.mode === "molar_mass") {
      const data = await api("/api/stoich", { params: { mode: "molar_mass", formula: v.formula } });
      const items = Object.entries(data.composition).map(([el, c]) => [el, c.percent]);
      showResult(`<div class="card"><h3>Masse molaire</h3>
        <div class="k">${escapeHtml(chem(data.formula))} ${badge(data.confidence)}</div>
        <div class="hero">${escapeHtml(data.molar_mass_g_mol)} <span class="k">g/mol</span></div>
        <table><thead><tr><th class="k">Élément</th><th class="k">Atomes</th><th class="k">g/mol</th><th class="k">% massique</th></tr></thead>
        <tbody>${Object.entries(data.composition).map(([el, c]) =>
          `<tr><td class="v">${escapeHtml(el)}</td><td class="v">${escapeHtml(c.count)}</td>` +
          `<td class="v">${escapeHtml(c.mass_g_mol)}</td><td class="v">${escapeHtml(c.percent)} %</td></tr>`
        ).join("")}</tbody></table>
        ${barChart({ title: "Composition massique", unit: "%", items })}
        <div class="src">${escapeHtml(data.source)}</div></div>`, "Masse molaire");
    } else {
      const amounts_g = parseKeyValues(v.amounts, "Masses initiales");
      const data = await api("/api/stoich", { params: { mode: "limiting", equation: v.equation, amounts_g } });
      showResult(`<div class="card"><h3>Réactif limitant</h3>
        <p class="tp-eq">${escapeHtml(chem(data.balanced_equation))}</p>
        <div class="k">Réactif limitant ${pill(chem(data.limiting_reagent), "warn")}</div>
        <div class="hero">ξₘₐₓ = ${escapeHtml(data.max_extent_mol)} <span class="k">mol</span></div>
        <table><thead><tr><th class="k">Réactif</th><th class="k">Initial (g)</th><th class="k">Initial (mol)</th><th class="k">Excès (g)</th></tr></thead>
        <tbody>${data.reactants.map((r) =>
          `<tr><td class="v">${escapeHtml(chem(r.species))}${r.is_limiting ? " ★" : ""}</td>` +
          `<td class="v">${escapeHtml(r.initial_g)}</td><td class="v">${escapeHtml(r.initial_mol)}</td>` +
          `<td class="v">${escapeHtml(r.excess_g)}</td></tr>`
        ).join("")}</tbody></table>
        <table><thead><tr><th class="k">Produit</th><th class="k">Théorique (mol)</th><th class="k">Théorique (g)</th></tr></thead>
        <tbody>${data.products.map((p) =>
          `<tr><td class="v">${escapeHtml(chem(p.species))}</td><td class="v">${escapeHtml(p.theoretical_mol)}</td>` +
          `<td class="v">${escapeHtml(p.theoretical_g)} g</td></tr>`
        ).join("")}</tbody></table>
        <div class="src">${escapeHtml(data.method)}</div></div>`, "Réactif limitant");
    }
  });
  const mode = form.elements.mode;
  const sync = () => {
    form.querySelectorAll("label[data-field]").forEach((label) => {
      const name = label.dataset.field;
      label.classList.toggle("hidden", name !== "mode" && !STOICH_FIELDS[mode.value].includes(name));
    });
    if (mode.value === "limiting" && form.elements.equation.value.includes("KMnO4")) {
      form.elements.equation.value = "Fe + O2 -> Fe2O3";
    }
  };
  mode.addEventListener("change", sync);
  sync();
}

/* ------------------------------------------------------------------ thermo */
function thermoTool() {
  selectTool("btn-thermo", getLang() === "en" ? "Thermodynamics" : "Thermodynamique");
  const form = openForm([
    { name: "equation", label: "Équation de la réaction", value: "N2(g) + 3 H2(g) -> 2 NH3(g)" },
    { name: "temperature_K", label: "Température (K — 298.15 par défaut)", value: "298.15" },
  ], "Calculer", async (v) => {
    const temp = v.temperature_K.trim() ? number(v.temperature_K, "Température") : 298.15;
    const data = await api("/api/thermo", { params: { equation: v.equation, temperature_K: temp } });
    const balBadge = data.balance?.balanced
      ? pill("Équation équilibrée", "good")
      : pill("Attention : équation non équilibrée", "bad");
    const spontBadge = data.spontaneous === null
      ? ""
      : pill(data.spontaneous ? "Spontanée (ΔG < 0)" : "Non spontanée (ΔG > 0)", data.spontaneous ? "good" : "warn");
    const items = [];
    if (data.dH_kJ_mol !== null) items.push(["ΔH°", data.dH_kJ_mol]);
    if (data.dG_kJ_mol !== null) items.push([`ΔG(${data.temperature_K} K)`, data.dG_kJ_mol]);
    showResult(`<div class="card"><h3>Thermodynamique ${learnButton("thermo")}</h3>
      <p class="tp-eq">${escapeHtml(chem(v.equation))}</p>
      <div class="groups">${balBadge}${spontBadge}</div>
      ${envelopeTable({ "ΔH°": data.envelope })}
      <table><tbody>
        ${data.dG_kJ_mol !== null ? `<tr><td class="k">ΔG (${escapeHtml(data.temperature_K)} K)</td><td class="v">${escapeHtml(data.dG_kJ_mol)} kJ/mol</td></tr>` : ""}
        ${data.dS_J_mol_K !== null ? `<tr><td class="k">ΔS° (298 K)</td><td class="v">${escapeHtml(data.dS_J_mol_K)} J/(mol·K)</td></tr>` : ""}
        ${data.equilibrium?.K_T ? `<tr><td class="k">K (${escapeHtml(data.temperature_K)} K)</td><td class="v">${escapeHtml(data.equilibrium.K_T)}</td></tr>` : ""}
        ${data.inversion_T_K !== null ? `<tr><td class="k">T d'inversion (ΔG = 0)</td><td class="v">${escapeHtml(data.inversion_T_K)} K</td></tr>` : ""}
      </tbody></table>
      ${data.dG_kJ_mol === null
        ? `<div class="src">ΔG / K : ${escapeHtml(data.equilibrium.reason)} (manquant : ${escapeHtml((data.missing_data || []).join(", "))})</div>`
        : ""}
      ${items.length ? barChart({ title: "Énergies de réaction", unit: "kJ/mol", items }) : ""}
      <div class="src">${escapeHtml(data.source)}</div></div>`, "Thermodynamique");
  });
  form.insertAdjacentHTML("beforeend",
    `<details class="ids"><summary>Espèces disponibles (à saisir sans indices)</summary><div>${THERMO_IDS.map((id) => escapeHtml(chem(id))).join(", ")}</div></details>`);
}

/* ------------------------------------------------------------- equilibrium */
const EQ_FIELDS = {
  ph: ["concentration", "pka"],
  polyprotic: ["concentration", "pkas"],
  titration: ["analyte_type", "conc_acid", "vol_acid_mL", "conc_titrant", "pkas"],
  buffer: ["concentration_acid", "concentration_base", "pka"],
  ksp: ["compound", "common"],
  ice: ["equation", "K", "initial"],
  cell: ["cathode", "anode", "Q", "temperature_K"],
};

async function phSweep(pka) {
  const logs = Array.from({ length: 13 }, (_, i) => -6 + i * 0.5);
  const points = await Promise.all(logs.map(async (log) => {
    const params = { mode: "ph", concentration: 10 ** log };
    if (pka !== undefined) params.pka = pka;
    try { return [log, (await api("/api/equilibrium", { params })).ph]; }
    catch { return [log, null]; }
  }));
  return lineChart({ title: "pH selon la concentration", xLabel: "log₁₀ de la concentration (mol/L)", yLabel: "pH",
    series: [{ points, line: true }],
    note: pka === undefined ? "Acide fort (bilan de charges exact avec Kw)." : `pKa ${pka}, bilan de charges exact.` });
}

function titrationResultView(data) {
  const eqPts = data.equivalence_points || [];
  const halfPts = data.half_equivalence_points || [];
  const eqRows = eqPts.map((pt) => {
    const inds = (pt.indicators || []).map((ind) =>
      `<span class="ind-swatch" style="background:linear-gradient(90deg, ${escapeHtml(ind.acid_color)} 0%, ${escapeHtml(ind.base_color)} 100%)"></span>` +
      `<span>${escapeHtml(ind.indicator)} (${escapeHtml(ind.low)}–${escapeHtml(ind.high)})</span>`
    ).join("<br>") || "<small>Aucun indicateur du catalogue dans cette zone</small>";
    return `<tr>
      <td class="k">Équivalence #${escapeHtml(pt.index)}</td>
      <td class="v">${escapeHtml(pt.volume_mL)} mL</td>
      <td class="v"><strong>pH ${escapeHtml(pt.ph)}</strong></td>
      <td class="k">${inds}</td>
    </tr>`;
  }).join("");

  const halfHtml = halfPts.length
    ? `<div class="groups">${halfPts.map((h) =>
        `<span class="pill">½-éq #${escapeHtml(h.index)} : ${escapeHtml(h.volume_mL)} mL → pH ${escapeHtml(h.ph)} (pKa ${escapeHtml(h.pka)})</span>`
      ).join("")}</div>`
    : "";

  const firstEq = eqPts[0];
  const phChart = lineChart({
    title: `Courbe de titrage pH(V) — ${data.acid_type}`,
    xLabel: "Volume de base forte versé Vb (mL)",
    yLabel: "pH",
    yDomain: [0, 14],
    series: [{ label: "pH(V)", points: data.curve, line: true, dots: false }],
    vline: firstEq ? { x: firstEq.volume_mL, label: `Veq ${firstEq.volume_mL} mL` } : null,
    note: `pH initial = ${data.initial_ph} · ${data.method}`,
  });

  const derivChart = data.derivative_curve?.length
    ? lineChart({
        title: "Courbe dérivée première dpH/dV",
        xLabel: "Volume versé Vb (mL)",
        yLabel: "dpH / dV",
        series: [{ label: "dpH/dV", points: data.derivative_curve, line: true, dots: false }],
        vline: firstEq ? { x: firstEq.volume_mL, label: `Pic Veq` } : null,
      })
    : "";

  return `<div class="groups">${badge(data.confidence)}
      <span class="pill info">${escapeHtml(data.acid_type)}</span>
      <span class="pill">pH₀ = ${escapeHtml(data.initial_ph)}</span></div>
    ${halfHtml}
    ${phChart}
    ${derivChart}
    <table><thead><tr><th>Point</th><th>Volume</th><th>pH</th><th>Indicateur(s) conseillé(s)</th></tr></thead>
      <tbody>${eqRows}</tbody></table>
    <div class="src">${escapeHtml(data.source || "")}</div>`;
}

function equilibriumTool() {
  selectTool("btn-equilibrium", getLang() === "en" ? "Equilibria" : "Équilibres");
  const form = openForm([
    { name: "mode", label: "Calcul", value: "ph", options: [
      ["ph", "pH (acide fort / faible)"],
      ["titration", "Courbe de titrage (pH + dpH/dV + indicateur)"],
      ["polyprotic", "Spéciation polyacide (HₙA)"],
      ["buffer", "Tampon (Henderson-Hasselbalch + exact)"],
      ["ksp", "Solubilité (Ks)"],
      ["ice", "Tableau d'avancement (ICE)"],
      ["cell", "Pile électrochimique (Nernst)"],
    ] },
    { name: "analyte_type", label: "Type de titrage", value: "acid", options: [
      ["acid", "Acide (fort / polyacide) titré par NaOH"],
      ["base", "Base (forte / faible, pKa BH⁺) titrée par HCl"],
    ] },
    { name: "concentration", label: "Concentration analytique (mol/L)", value: "0.1" },
    { name: "conc_acid", label: "Concentration analyte C₀ (mol/L)", value: "0.1" },
    { name: "vol_acid_mL", label: "Volume analyte V₀ (mL)", value: "25" },
    { name: "conc_titrant", label: "Concentration titrant Ct (mol/L)", value: "0.1" },
    { name: "pka", label: "pKa (vide = acide fort)", value: "4.74" },
    { name: "pkas", label: "pKa successifs (vide = acide fort ; ex. 4.74 ou 2.12, 7.21, 12.32)", value: "4.74" },
    { name: "concentration_acid", label: "Concentration acide [HA] (mol/L)", value: "0.1" },
    { name: "concentration_base", label: "Concentration base [A⁻] (mol/L)", value: "0.1" },
    { name: "compound", label: "Composé", value: "AgCl", options: COMPOUNDS },
    { name: "common", label: "Ion commun, mol/L (vide = eau pure)", value: "" },
    { name: "cathode", label: "Couple à la cathode", value: "Cu2+/Cu", options: COUPLES },
    { name: "anode", label: "Couple à l'anode", value: "Zn2+/Zn", options: COUPLES },
    { name: "Q", label: "Quotient réactionnel Q (1 = standard)", value: "1" },
    { name: "temperature_K", label: "Température (K)", value: "298.15" },
    { name: "equation", label: "Équation", value: "A(g) + B(g) -> 2 C(g)" },
    { name: "K", label: "Constante d'équilibre K", value: "64" },
    { name: "initial", label: "Concentrations initiales (espèce=mol/L)", value: "A(g)=1, B(g)=1, C(g)=0" },
  ], "Calculer", async (v) => {
    const params = { mode: v.mode };
    if (v.mode === "ph") {
      params.concentration = number(v.concentration, "Concentration");
      if (v.pka.trim()) params.pka = number(v.pka, "pKa");
    } else if (v.mode === "titration") {
      params.analyte_type = v.analyte_type;
      params.conc_acid = number(v.conc_acid, "C₀");
      params.vol_acid_mL = number(v.vol_acid_mL, "V₀");
      params.conc_titrant = number(v.conc_titrant, "Ct");
      if (v.pkas.trim()) params.pkas = v.pkas.split(",").map((x) => number(x, "pKa"));
    } else if (v.mode === "polyprotic") {
      params.concentration = number(v.concentration, "Concentration");
      params.pkas = v.pkas.split(",").map((x) => number(x, "pKa"));
    } else if (v.mode === "buffer") {
      params.concentration_acid = number(v.concentration_acid, "[HA]");
      params.concentration_base = number(v.concentration_base, "[A⁻]");
      params.pka = number(v.pka, "pKa");
    } else if (v.mode === "ksp") {
      params.compound = v.compound;
      if (v.common.trim()) params.common_ion_concentration = number(v.common, "Ion commun");
    } else if (v.mode === "cell") {
      params.cathode = v.cathode;
      params.anode = v.anode;
      if (v.Q.trim()) params.Q = number(v.Q, "Q");
      if (v.temperature_K.trim()) params.temperature_K = number(v.temperature_K, "Température");
    } else {
      params.equation = v.equation;
      params.K = number(v.K, "K");
      params.initial_concentrations = parseKeyValues(v.initial, "Concentrations initiales");
    }
    const data = await api("/api/equilibrium", { params });
    if (v.mode === "titration") {
      showResult(`<div class="card"><h3>Console de titrage ${learnButton("ph")}</h3>
        ${titrationConsoleHtml(data)}</div>`, "Titrage acide-base");
      bindTitrationConsole($("out"), data);
      return;
    }
    let graph = "";
    if (v.mode === "ph") {
      graph = await phSweep(params.pka);
    } else if (v.mode === "polyprotic" && data.speciation_curves) {
      const series = Object.entries(data.speciation_curves).map(([lbl, pts]) => ({
        label: lbl, points: pts, line: true, dots: false,
      }));
      graph = lineChart({
        title: "Diagramme de prédominance α(pH)",
        xLabel: "pH", yLabel: "Fraction α", yDomain: [0, 1],
        series, vline: { x: data.ph, label: `pH ${data.ph}` },
        note: `Espèces : ${Object.keys(data.speciation_curves).join(" · ")}`,
      });
    }
    showResult(`<div class="card"><h3>Équilibre ${learnButton(v.mode === "ksp" ? "ksp" : "ph")}</h3>
      ${dataView(data)}${graph}</div>`, "Équilibre");
  });
  const mode = form.elements.mode;
  const sync = () => form.querySelectorAll("label[data-field]").forEach((label) => {
    const name = label.dataset.field;
    label.classList.toggle("hidden", name !== "mode" && !EQ_FIELDS[mode.value].includes(name));
  });
  mode.addEventListener("change", sync);
  sync();
}

/* --------------------------------------------------------------------- lab */
function labTool() {
  selectTool("btn-lab", getLang() === "en" ? "Mixtures" : "Mélanges");
  openForm([
    { name: "a", label: "Espèce A", value: "HCl", options: SPECIES },
    { name: "aMoles", label: "Quantité de A (mol)", value: "0.01" },
    { name: "b", label: "Espèce B", value: "NaOH", options: SPECIES },
    { name: "bMoles", label: "Quantité de B (mol)", value: "0.005" },
    { name: "volume", label: "Volume total (L)", value: "1.0" },
  ], "Mélanger", async (v) => {
    const data = await api("/api/lab", { params: {
      mode: "state", volume_l: number(v.volume, "Volume"),
      contents: [
        { species: v.a.trim(), moles: number(v.aMoles, "Quantité de A") },
        { species: v.b.trim(), moles: number(v.bMoles, "Quantité de B") },
      ] } });
    const ph = data.ph.ph !== undefined ? data.ph.ph : "non calculé";
    showResult(`<div class="card"><h3>Mélange ${learnButton("ph")}</h3>
      <div class="k">pH ${data.ph.confidence ? badge(data.ph.confidence) : ""}</div>
      <div class="hero">${escapeHtml(ph)}</div>
      <div class="src">${escapeHtml(data.ph.method || data.ph.reason || "")}</div>
      ${data.precipitates.length
        ? `<div class="src">précipité : ${data.precipitates.map((p) =>
            `${escapeHtml(chem(p.precipitate))} (${escapeHtml(p.moles_precipitated)} mol, Ks ${escapeHtml(p.ksp)})`).join(", ")}</div>`
        : '<div class="src">aucun précipité</div>'}
      <table><tbody>${Object.entries(data.ions_M).map(([ion, c]) =>
        `<tr><td class="k">${escapeHtml(chem(ion))}</td><td class="v">${escapeHtml(c)} mol/L</td></tr>`).join("")}</tbody></table>
      ${barChart({ title: "Concentrations des ions", unit: "mol/L", items: Object.entries(data.ions_M).map(([ion, c]) => [chem(ion), c]) })}
      <div class="src">${escapeHtml(data.method_note)}</div></div>`, "Mélange");
  });
}

function titrationTool() {
  selectTool("btn-titrate", getLang() === "en" ? "Titration" : "Titrage");
  openForm([
    { name: "acid", label: "Espèce titrée", value: "CH3COOH", options: SPECIES },
    { name: "moles", label: "Quantité titrée (mol)", value: "0.01" },
    { name: "volume", label: "Volume titré (L)", value: "0.1" },
    { name: "titrant", label: "Titrant (acide ou base forte)", value: "NaOH", options: TITRANTS },
    { name: "conc", label: "Concentration du titrant (mol/L)", value: "1.0" },
  ], "Lancer le titrage", async (v) => {
    const data = await api("/api/lab", { params: {
      mode: "titrate", volume_l: number(v.volume, "Volume"),
      contents: [{ species: v.acid.trim(), moles: number(v.moles, "Moles") }],
      titrant: { species: v.titrant.trim(), concentration_M: number(v.conc, "Concentration") },
      increments: 40 } });
    showResult(`<div class="card"><h3>Courbe de titrage ${learnButton("ph")}</h3>
      ${lineChart({ title: "pH selon le volume versé", xLabel: "Volume versé (L)", yLabel: "pH", yDomain: [0, 14],
        series: [{ points: data.curve.map((p) => [p.volume_added_l, p.ph]), line: true }],
        vline: { x: Number(data.equivalence_volume_l), label: "V(eq)" } })}
      <div class="src">V(eq) = ${escapeHtml(data.equivalence_volume_l)} L</div></div>`, "Titrage");
  });
}

/* ---------------------------------------------------------------- kinetics */
const KIN_FIELDS = {
  fit: ["times", "conc"],
  fit_arrhenius: ["temps", "ks"],
};

function kineticsTool() {
  selectTool("btn-kinetics", getLang() === "en" ? "Kinetics" : "Cinétique");
  const form = openForm([
    { name: "mode", label: "Analyse", value: "fit", options: [
      ["fit", "Déterminer l'ordre (0 / 1 / 2)"],
      ["fit_arrhenius", "Régression d'Arrhenius (Ea, A)"],
    ] },
    { name: "times", label: "Temps, séparés par des virgules", value: "0, 100, 200, 400, 800" },
    { name: "conc", label: "Concentrations, séparées par des virgules", value: "1.0, 0.7408, 0.5488, 0.3012, 0.0907" },
    { name: "temps", label: "Températures (K), séparées par des virgules", value: "290, 310, 330, 350" },
    { name: "ks", label: "Constantes k, séparées par des virgules", value: "0.031, 0.23, 1.33, 6.42" },
  ], "Calculer", async (v) => {
    const list = (s, label) => s.split(",").map((x) => number(x, label));
    if (v.mode === "fit_arrhenius") {
      const temperatures_K = list(v.temps, "Chaque température");
      const rate_constants = list(v.ks, "Chaque constante k");
      const data = await api("/api/kinetics", { params: { mode: "fit_arrhenius", temperatures_K, rate_constants } });
      const pts = temperatures_K.map((t, i) => [1000 / t, Math.log(rate_constants[i])]);
      const chart = lineChart({
        title: "Droite d'Arrhenius : ln(k) selon 1000 / T",
        xLabel: "1000 / T (K⁻¹)", yLabel: "ln(k)",
        series: [{ points: pts, line: false }, { points: fitLine(pts), line: true, dots: false, dashed: true }],
        note: "Pente = -Ea / (1000 R).",
      });
      showResult(`<div class="card"><h3>Régression d'Arrhenius ${learnButton("kinetics_math")}</h3>
        <div class="k">Énergie d'activation Ea ${badge(data.confidence)}</div>
        <div class="hero">${escapeHtml(data.Ea_kJ_mol)} <span class="k">kJ/mol</span></div>
        <table><tbody>
          <tr><td class="k">Facteur pré-exponentiel A</td><td class="v">${escapeHtml(data.A)}</td></tr>
          <tr><td class="k">ln(A)</td><td class="v">${escapeHtml(data.ln_A)}</td></tr>
          <tr><td class="k">Coefficient R²</td><td class="v">${escapeHtml(data.r2)}</td></tr>
        </tbody></table>
        ${chart}
        <div class="src">${escapeHtml(data.source)}</div></div>`, "Arrhenius");
      return;
    }
    const times = list(v.times, "Chaque temps");
    const concentrations = list(v.conc, "Chaque concentration");
    const data = await api("/api/kinetics", { params: { mode: "fit", times, concentrations } });
    const plot = (title, yLabel, transform, fitted) => {
      const points = times.map((t, i) => [t, transform(concentrations[i])]);
      const series = [{ points, line: !fitted }];
      if (fitted) series.push({ points: fitLine(points.filter((p) => Number.isFinite(p[1]))), line: true, dots: false, dashed: true });
      return lineChart({ title, xLabel: "Temps", yLabel, series,
        note: fitted ? "Pointillés : droite ajustée. Un meilleur alignement appuie cet ordre." : "" });
    };
    const tabs = [
      ["Données", plot("Concentration selon le temps", "[A]", (c) => c, false)],
      ["Ordre 0", plot("Test d'ordre 0", "[A]", (c) => c, true)],
      ["Ordre 1", plot("Test d'ordre 1", "ln [A]", (c) => Math.log(c), true)],
      ["Ordre 2", plot("Test d'ordre 2", "1 / [A]", (c) => 1 / c, true)],
    ];
    const graphs = `<div class="tabset"><div class="tabs" role="group" aria-label="Graphes cinétiques">${tabs.map(([name], i) =>
        `<button type="button" data-tab="${i}" aria-pressed="${i === 0}">${name}</button>`).join("")}</div>${
        tabs.map(([, html], i) => `<div data-panel="${i}"${i ? ' class="hidden"' : ""}>${html}</div>`).join("")}</div>` +
      barChart({ title: "R² selon l'ordre", unit: "R²",
        items: Object.entries(data.all_orders).map(([o, r]) => [`ordre ${o}`, r.r2]) });
    showResult(`<div class="card"><h3>Loi de vitesse ${learnButton("kinetics_math")}</h3>
      <div class="k">Meilleur ordre</div><div class="hero">${escapeHtml(data.best_order)}</div>
      <div>k = <b>${escapeHtml(data.k)}</b> · R² = ${escapeHtml(data.r2)} · t₁/₂ = ${escapeHtml(data.half_life)}</div>
      <table><tbody>${Object.entries(data.all_orders).map(([o, r]) =>
        `<tr><td class="k">ordre ${escapeHtml(o)}</td><td class="v">k=${escapeHtml(r.k)}</td><td class="v">R²=${escapeHtml(r.r2)}</td></tr>`).join("")}</tbody></table>
      ${graphs}
      <div class="src">${escapeHtml(data.source)}</div></div>`, "Cinétique");
  });
  const mode = form.elements.mode;
  const sync = () => form.querySelectorAll("label[data-field]").forEach((label) => {
    const name = label.dataset.field;
    label.classList.toggle("hidden", name !== "mode" && !KIN_FIELDS[mode.value].includes(name));
  });
  mode.addEventListener("change", sync);
  sync();
}

export function initPanels(getSmilesFn) {
  document.body.addEventListener("click", (ev) => {
    const tab = ev.target.closest("button[data-tab]");
    if (!tab) return;
    const set = tab.closest(".tabset");
    set.querySelectorAll("button[data-tab]").forEach((b) => b.setAttribute("aria-pressed", String(b === tab)));
    set.querySelectorAll("[data-panel]").forEach((p) => p.classList.toggle("hidden", p.dataset.panel !== tab.dataset.tab));
  });

  document.body.addEventListener("click", (ev) => {
    const button = ev.target.closest(".enlarge-btn");
    if (!button) return;
    const copy = button.closest("figure").cloneNode(true);
    copy.querySelector(".enlarge-btn").remove();
    $("chart-large").replaceChildren(copy);
    $("modal-chart").showModal();
  });

  document.body.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-learn]");
    if (!btn) return;
    clearError();
    try {
      const data = await api(`/api/learn/${btn.dataset.learn}`);
      const list = (items) => `<ul>${items.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`;
      showResult(`<div class="card"><h3>${escapeHtml(data.title)}</h3>
        <p>${escapeHtml(data.what_we_compute)}</p>
        <b>Fonctionnement</b>${list(data.how_it_works)}
        <b>Limites connues</b>${list(data.limits)}
        <div class="src">${data.sources.map((s) => escapeHtml(s)).join("<br>")}</div></div>`);
    } catch (err) { showError(err); }
  });

  $("btn-stoich").addEventListener("click", stoichTool);
  $("btn-thermo").addEventListener("click", thermoTool);
  $("btn-equilibrium").addEventListener("click", equilibriumTool);
  $("btn-lab").addEventListener("click", labTool);
  $("btn-titrate").addEventListener("click", titrationTool);
  $("btn-kinetics").addEventListener("click", kineticsTool);

  $("btn-save-notebook").addEventListener("click", async () => {
    selectTool(null, getLang() === "en" ? "Save notebook" : "Enregistrer le cahier");
    try {
      const smiles = await getSmilesFn();
      const id = "nb-" + Date.now();
      const data = await api("/api/notebook", { params: {
        mode: "save", notebook_id: id,
        payload: { title: `session ${id}`, smiles, saved_with: "ChemFlux Universal" } } });
      showResult(`<div class="card"><h3>Cahier enregistré</h3>
        <div class="src">${escapeHtml(data.path)}</div></div>`, "Cahier enregistré");
    } catch (err) { showError(err); }
  });

  $("btn-load-notebook").addEventListener("click", async () => {
    selectTool("btn-load-notebook", getLang() === "en" ? "Notebooks" : "Cahiers");
    try {
      const data = await api("/api/notebook", { params: { mode: "list" } });
      showResult(`<div class="card"><h3>Cahiers (${data.notebooks.length})</h3>
        ${data.notebooks.length
          ? `<table><tbody>${data.notebooks.map((n) =>
              `<tr><td class="v">${escapeHtml(n.title || n.notebook_id)}</td><td class="k">${escapeHtml(n.saved_at || "")}</td></tr>`).join("")}</tbody></table>`
          : '<div class="src">aucun cahier enregistré</div>'}</div>`);
    } catch (err) { showError(err); }
  });
}
