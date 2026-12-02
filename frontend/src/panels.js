/** Shared UI helpers + Thermo/Equilibrium, Lab, Kinetics, Notebook, Learn (P3-P7). */
import { api } from "./api.js";
import { chem } from "./chem.js";
import { PROPERTY, UNITS } from "./labels.js";
import { lineChart, barChart, fitLine } from "./charts.js";
import { SPECIES, TITRANTS, COMPOUNDS, COUPLES, THERMO_IDS } from "./catalog.js";

const $ = (id) => document.getElementById(id);

export function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

export function badge(c) {
  const level = { high: "élevée", medium: "moyenne", low: "faible" }[c] || c;
  return `<span class="badge ${escapeHtml(c)}">confiance ${escapeHtml(level)}</span>`;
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

/** Inline form (replaces window.prompt). fields: [{name, label, value, options?}] */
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
    $("results").innerHTML = "";
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
      await onSubmit(Object.fromEntries(new FormData(form)));
    } catch (err) { showError(err); } finally { button.disabled = false; }
  });
  $("tool-form").replaceChildren(form);
  return form;
}

export function number(text, label) {
  const n = Number(String(text).trim());
  if (!String(text).trim() || !Number.isFinite(n)) {
    throw { code: "UI", error: `${label} : nombre attendu`, hint: "Utilisez un point décimal, ex. 0.1" };
  }
  return n;
}

export function envelopeTable(env) {
  return `<table><tbody>${Object.entries(env).map(([k, e]) =>
    `<tr><td class="k">${escapeHtml(PROPERTY[k] || k)}</td>` +
    `<td class="v">${escapeHtml(k === "formula" ? chem(e.value) : e.value)} <span class="k">${escapeHtml(UNITS[e.units] ?? e.units)}</span></td>` +
    `<td>${badge(e.confidence)}</td></tr>`).join("")}</tbody></table>`;
}

export function learnButton(topic) {
  return `<button type="button" class="learn-btn" data-learn="${escapeHtml(topic)}">Méthode de calcul</button>`;
}

const LABELS = { h_aq_M: "[H⁺] (mol/L)", method: "Méthode", source: "Source" };
const labelFor = (key) => LABELS[key] ||
  key.charAt(0).toUpperCase() + key.slice(1).replace(/_/g, " ");

/** Readable key/value view of any equilibrium response. */
function dataView(data) {
  const text = (v) => escapeHtml(v !== null && typeof v === "object" ? JSON.stringify(v) : v);
  const hero = data.ph !== undefined && typeof data.ph !== "object"
    ? `<div class="k">pH</div><div class="hero">${escapeHtml(data.ph)}</div>` : "";
  const skip = new Set(["mode", "method", "source", "confidence", ...(hero ? ["ph"] : [])]);
  const rows = Object.entries(data).filter(([k]) => !skip.has(k)).map(([k, v]) =>
    `<tr><td class="k">${escapeHtml(labelFor(k))}</td><td class="v">${text(v)}</td></tr>`).join("");
  return hero + `<table><tbody>${rows}</tbody></table>` +
    (data.confidence ? `<div class="src">${badge(data.confidence)}</div>` : "") +
    ["method", "source"].filter((k) => data[k]).map((k) =>
      `<div class="src">${labelFor(k)}: ${text(data[k])}</div>`).join("");
}

function thermoTool() {
  selectTool("btn-thermo", "Thermodynamique");
  const form = openForm([{ name: "equation", label: "Équation de la réaction",
    value: "CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(l)" }], "Calculer", async (v) => {
    const data = await api("/api/thermo", { params: { equation: v.equation } });
    showResult(`<div class="card"><h3>Thermodynamique ${learnButton("thermo")}</h3>
      <p class="tp-eq">${escapeHtml(chem(v.equation))}</p>
      ${envelopeTable({ "ΔH": data.envelope })}
      ${data.dG_kJ_mol !== null
        ? `<div class="src">ΔG = ${escapeHtml(data.dG_kJ_mol)} kJ/mol · K(298K) = ${escapeHtml(data.equilibrium.K_298K)}</div>`
        : `<div class="src">ΔG / K: ${escapeHtml(data.equilibrium.reason)} (manquant : ${escapeHtml((data.missing_data || []).join(", "))})</div>`}
      ${barChart({ title: "Énergies de réaction", unit: "kJ/mol",
        items: [["ΔH", data.envelope.value], ["ΔG", data.dG_kJ_mol]] })}
      <div class="src">${escapeHtml(data.source)}</div></div>`, "Thermodynamique");
  });
  form.insertAdjacentHTML("beforeend",
    `<details class="ids"><summary>Espèces disponibles (à saisir sans indices)</summary><div>${THERMO_IDS.map((id) => escapeHtml(chem(id))).join(", ")}</div></details>`);
}

const EQ_FIELDS = {
  ph: ["concentration", "pka"], buffer: ["equation", "K"],
  ksp: ["compound", "common"], ice: ["equation", "K"], cell: ["cathode", "anode"],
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
    note: pka === undefined ? "Acide fort, calculé par le moteur." : `pKa ${pka}, calculé par le moteur.` });
}

function equilibriumTool() {
  selectTool("btn-equilibrium", "Équilibres");
  const form = openForm([
    { name: "mode", label: "Calcul", value: "ph", options: [["ph", "pH"], ["buffer", "Tampon"], ["ksp", "Solubilité (Ks)"], ["ice", "Tableau d'avancement"], ["cell", "Pile"]] },
    { name: "concentration", label: "Concentration (mol/L)", value: "0.1" },
    { name: "pka", label: "pKa (vide = acide fort)", value: "4.74" },
    { name: "compound", label: "Composé", value: "AgCl", options: COMPOUNDS },
    { name: "common", label: "Ion commun, mol/L (vide = eau pure)", value: "" },
    { name: "cathode", label: "Couple à la cathode", value: "Cu2+/Cu", options: COUPLES },
    { name: "anode", label: "Couple à l'anode", value: "Zn2+/Zn", options: COUPLES },
    { name: "equation", label: "Équation", value: "A(g) + B(g) -> 2 C(g)" },
    { name: "K", label: "K", value: "64" },
  ], "Calculer", async (v) => {
    const params = { mode: v.mode };
    if (v.mode === "ph") {
      params.concentration = number(v.concentration, "Concentration");
      if (v.pka.trim()) params.pka = number(v.pka, "pKa");
    } else if (v.mode === "ksp") {
      params.compound = v.compound;
      if (v.common.trim()) params.common_ion_concentration = number(v.common, "Ion commun");
    } else if (v.mode === "cell") {
      params.cathode = v.cathode;
      params.anode = v.anode;
    } else {
      params.equation = v.equation;
      params.K = number(v.K, "K");
    }
    const data = await api("/api/equilibrium", { params });
    const graph = v.mode === "ph" ? await phSweep(params.pka) : "";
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

function labTool() {
  selectTool("btn-lab", "Mélanges");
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
  selectTool("btn-titrate", "Titrage");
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

function kineticsTool() {
  selectTool("btn-kinetics", "Cinétique");
  openForm([
    { name: "times", label: "Temps, séparés par des virgules", value: "0, 100, 200, 400, 800" },
    { name: "conc", label: "Concentrations, séparées par des virgules", value: "1.0, 0.7408, 0.5488, 0.3012, 0.0907" },
  ], "Ajuster la loi de vitesse", async (v) => {
    const list = (s, label) => s.split(",").map((x) => number(x, label));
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
      <div>k = <b>${escapeHtml(data.k)}</b> · R² = ${escapeHtml(data.r2)}</div>
      <table><tbody>${Object.entries(data.all_orders).map(([o, r]) =>
        `<tr><td class="k">ordre ${escapeHtml(o)}</td><td class="v">k=${escapeHtml(r.k)}</td><td class="v">R²=${escapeHtml(r.r2)}</td></tr>`).join("")}</tbody></table>
      ${graphs}
      <div class="src">${escapeHtml(data.source)}</div></div>`, "Cinétique");
  });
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

  $("btn-thermo").addEventListener("click", thermoTool);
  $("btn-equilibrium").addEventListener("click", equilibriumTool);
  $("btn-lab").addEventListener("click", labTool);
  $("btn-titrate").addEventListener("click", titrationTool);
  $("btn-kinetics").addEventListener("click", kineticsTool);

  $("btn-save-notebook").addEventListener("click", async () => {
    selectTool(null, "Enregistrer le cahier");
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
    selectTool("btn-load-notebook", "Cahiers enregistrés");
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
