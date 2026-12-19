/** ChemFlux Universal — main UI logic (plain ES module).
 *  Editor: Ketcher (bundled locally). Viewer: 3Dmol (bundled locally).
 *  All analysis happens through the local Flask API — no network calls. */
import "@fontsource/ibm-plex-sans/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-500.css";
import "@fontsource/ibm-plex-sans/latin-600.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import { api } from "./api.js";
import { load3D, show3D, toggleSpin, toggleESP, playFrames } from "./viewer3d.js";
import {
  initPanels, selectTool, openForm, showResult, showError, clearError,
  envelopeTable, escapeHtml, badge,
} from "./panels.js";
import { lineChart } from "./charts.js";
import { molecule, predictionCards, drugLikenessCard } from "./results.js";
import { irResultCard, bindSpectroTabs } from "./spectro-ui.js";
import { huckelResultCard, bindHuckelInspector } from "./huckel-ui.js";
import { retroResultCard, bindRetroActions } from "./retro-ui.js";
import { mechGenResultCard, bindMechGenStepper, REAGENT_PRESETS } from "./mechgen-ui.js";
import { stereoResultCard, bindStereoActions } from "./stereo-ui.js";
import { MOLECULES } from "./catalog.js";
import { GROUP } from "./labels.js";
import { initI18n, t } from "./i18n.js";
import { initTheme } from "./theme.js";
import { initCustomizer } from "./customizer.js";
import { initExtras } from "./extras.js";
import { initBench } from "./bench.js";
import { initUiFx } from "./ui-fx.js";
import { compareCard } from "./compare-ui.js";
import { exportInspectorCsv, exportInspectorReport } from "./report.js";

/* The structure editor is the heaviest part of the app (about 29 MB). It loads in the
   background after first paint so the rest of the UI is usable immediately. */
const editorRoot = document.getElementById("ketcher-root");
editorRoot.innerHTML = `<div class="editor-skeleton" role="status"><div class="spin"></div><span data-i18n="editor-loading">${t("editor-loading")}</span></div>`;
window.addEventListener("ketcher-ready", () => editorRoot.querySelector(".editor-skeleton")?.remove(), { once: true });
import("./ketcher-island.jsx")
  .then((m) => m.mountKetcher(editorRoot))
  .catch((err) => {
    editorRoot.innerHTML = `<div class="editor-skeleton"><span>${t("editor-unavailable")}</span></div>`;
    console.error(err);
  });

const $ = (id) => document.getElementById(id);

const sidebar = $("sidebar");
const toolsButton = $("btn-tools");
const mobileNav = window.matchMedia("(max-width: 1000px)");
function setMobileNav(open) {
  sidebar.classList.toggle("mobile-open", open);
  toolsButton.setAttribute("aria-expanded", String(open));
}
function syncMobileNav(query) {
  sidebar.querySelectorAll("details").forEach((section) => { section.open = !query.matches; });
  setMobileNav(false);
}
syncMobileNav(mobileNav);
mobileNav.addEventListener("change", syncMobileNav);
toolsButton.addEventListener("click", () => {
  setMobileNav(!sidebar.classList.contains("mobile-open"));
});
sidebar.addEventListener("click", (event) => {
  if (mobileNav.matches && event.target.closest("button")) setMobileNav(false);
});

/* ------------------------------------------------------------------ health */
api("/api/health").catch(() => { /* backend offline */ });

/* ------------------------------------------------------------- smiles flow */
const FR_ALIASES = {
  aspirine: "aspirin", caféine: "caffeine", cafeine: "caffeine",
  éthanol: "ethanol", ethanol: "ethanol", benzène: "benzene", benzene: "benzene",
  "acide acétique": "acetic acid", "acide acetique": "acetic acid",
  eau: "water", méthanol: "methanol", methanol: "methanol",
  acétone: "acetone", acetone: "acetone", paracétamol: "acetaminophen",
  paracetamol: "acetaminophen", ibuprofène: "ibuprofen", ibuprofene: "ibuprofen",
};
/** A French/English library name ("aspirine", "aspirin") is accepted as well as SMILES. */
const byName = (text) => {
  const k = text.trim().toLowerCase();
  const alias = FR_ALIASES[k] || k;
  return MOLECULES.find((m) => m.name.toLowerCase() === alias)?.smiles || text;
};

async function currentSmiles() {
  const en = document.documentElement.lang === "en";
  const typed = $("smiles-input").value.trim();
  if (typed) return byName(typed);
  if (!window.ketcher) throw {
    error: en ? "Editor not ready" : "Éditeur non prêt", code: "UI",
    hint: en ? "Wait for the structure editor to finish loading." : "Attendez la fin du chargement de l’éditeur.",
  };
  const smiles = await window.ketcher.getSmiles();
  if (!smiles || !smiles.trim()) throw {
    error: en ? "No molecule" : "Aucune molécule", code: "UI",
    hint: en ? "Draw a molecule or enter a name or SMILES." : "Dessinez une molécule ou saisissez un nom ou un SMILES.",
  };
  return smiles.trim();
}

/* Load puts the molecule on the canvas, then clears the box so that later
   edits to the drawing are what the tools analyse. */
async function loadTyped() {
  const en = document.documentElement.lang === "en";
  const typed = $("smiles-input").value.trim();
  if (!typed || !window.ketcher) return;
  clearError();
  try {
    await window.ketcher.setMolecule(byName(typed));
    $("smiles-input").value = "";
  } catch (err) {
    showError({ code: "UI", error: en ? "Could not load molecule" : "Impossible de charger cette molécule", hint: String(err) });
  }
}
$("btn-load").addEventListener("click", loadTyped);
$("smiles-input").addEventListener("keydown", (ev) => {
  if (ev.key === "Enter") loadTyped();
});

/** Tools that run as soon as they are picked. */
function tool(id, title, run) {
  $(id).addEventListener("click", async () => {
    selectTool(id, t(id) || title);
    try { await run(await currentSmiles()); } catch (err) { showError(err); }
  });
}

/* ----------------------------------------------------------------- analyse */
tool("btn-analyse", "Analysis", async (smiles) => {
  const data = await api("/api/analyse", { input: { smiles } });
  showResult(`
    <div class="card">
      ${molecule(data.drawing, data.smiles)}
      ${drugLikenessCard(data.drug_likeness)}
      ${envelopeTable(data.envelope)}
      <div class="groups">${data.functional_groups
        .map((g) => `<span class="group-chip">${escapeHtml(GROUP[g.group.replace(/_/g, " ")] || g.group)} ×${escapeHtml(g.count)}</span>`)
        .join("") || `<span class="src">${escapeHtml(t("no-fg"))}</span>`}</div>
      ${data.warnings.map((w) => `<div class="src">${escapeHtml(t("warning"))}: ${escapeHtml(w)}</div>`).join("")}
    </div>`, t("btn-analyse"));
});

/* ---------------------------------------------------------------- compare */
$("btn-compare")?.addEventListener("click", () => {
  const en = document.documentElement.lang === "en";
  selectTool("btn-compare", t("btn-compare"));
  openForm([
    { name: "molA", label: en ? "Molecule A (name or SMILES)" : "Molécule A (nom ou SMILES)", value: "aspirin" },
    { name: "molB", label: en ? "Molecule B (name or SMILES)" : "Molécule B (nom ou SMILES)", value: "caffeine" },
  ], en ? "Compare" : "Comparer", async (v) => {
    const smiA = byName(v.molA.trim());
    const smiB = byName(v.molB.trim());
    const [resA, resB] = await Promise.all([
      api("/api/analyse", { input: { smiles: smiA } }),
      api("/api/analyse", { input: { smiles: smiB } }),
    ]);
    showResult(compareCard(resA, resB, v.molA.trim(), v.molB.trim()), t("btn-compare"));
  });
});

$("btn-export-csv")?.addEventListener("click", exportInspectorCsv);
$("btn-export-pdf")?.addEventListener("click", exportInspectorReport);

/* ----------------------------------------------------------------- stereo */
tool("btn-stereo", "CIP Stereochemistry", async (smiles) => {
  const data = await api("/api/stereo", { input: { smiles } });
  showResult(stereoResultCard(data), t("btn-stereo"));
  bindStereoActions($("results"), async (smi) => {
    if (window.ketcher) await window.ketcher.setMolecule(smi);
  }, data);
});

/* --------------------------------------------------------------------- 3d */
tool("btn-3d", "3D View", async (smiles) => {
  const [data] = await Promise.all([api("/api/3d", { input: { smiles } }), load3D()]);
  $("modal-3d").showModal();
  const topPct = data.conformers?.[0]?.boltzmann_pct;
  const boltz = topPct ? `, Boltzmann 298 K: ${topPct}% (${data.n_conformers_evaluated || 1} conf.)` : "";
  show3D($("viewer-3d"), data.molblock,
    `E = ${data.energy_kcal_per_mol} kcal/mol${boltz}, ${data.force_field} (${data.envelope.confidence})`,
    data.partial_charges || []);
});

let animTimer = null;
function stopAnimation() {
  if (animTimer) { clearInterval(animTimer); animTimer = null; }
}
$("btn-close-3d").addEventListener("click", () => $("modal-3d").close());
$("modal-3d").addEventListener("close", stopAnimation); // also covers Esc
$("btn-spin").addEventListener("click", () => { stopAnimation(); toggleSpin(); });
$("btn-esp").addEventListener("click", () => toggleESP());

function torsionCard(data) {
  return `<div class="card"><h3>${escapeHtml(t("btn-torsion"))}</h3>
    ${lineChart({ title: t("btn-torsion"), xLabel: "Dihedral (°)", yLabel: "Energy (kcal/mol)",
      series: [{ points: data.frames.map((f) => [f.dihedral_deg, f.energy_relative_kcal_per_mol])
        .sort((a, b) => a[0] - b[0]), line: true }] })}
    <div class="src">${escapeHtml(data.dihedral_atoms.join("-"))}, min ${escapeHtml(data.minimum_deg)}°, ${escapeHtml(data.method)}</div></div>`;
}

tool("btn-torsion", "Torsion Energy", async (smiles) => {
  const data = await api("/api/3d/scan", { input: { smiles }, params: { steps: 24 } });
  showResult(torsionCard(data), t("btn-torsion"));
});

/* Relaxed MMFF94 torsion scan played frame-by-frame (P4 animation). */
$("btn-animate").addEventListener("click", async () => {
  clearError();
  try {
    const smiles = await currentSmiles();
    const [data] = await Promise.all([api("/api/3d/scan", { input: { smiles }, params: { steps: 24 } }), load3D()]);
    stopAnimation();
    show3D($("viewer-3d"), data.frames[0].molblock, "");
    animTimer = playFrames($("viewer-3d"), data.frames, $("energy-label"), 300);
    showResult(torsionCard(data), t("btn-torsion"));
  } catch (err) { $("modal-3d").close(); showError(err); }
});

/* ---------------------------------------------------------------- predict */
tool("btn-predict", "Possible Reactions", async (smiles) => {
  const data = await api("/api/predict", { input: { smiles } });
  if (!data.reactions.length) {
    showResult(`<div class="card"><div class="src">${escapeHtml(data.reason || "No matching reaction rule.")}</div></div>`, t("btn-predict"));
    return;
  }
  showResult(predictionCards(data), t("btn-predict"));
});

/* ---------------------------------------------------------------- spectro */
tool("btn-spectro", "Spectroscopy", async (smiles) => {
  const data = await api("/api/spectro", { input: { smiles } });
  showResult(irResultCard(data), t("btn-spectro"));
  bindSpectroTabs($("results"), data);
});

/* ----------------------------------------------------------------- huckel */
tool("btn-huckel", "π Orbitals (Hückel)", async (smiles) => {
  const data = await api("/api/huckel", { input: { smiles } });
  showResult(huckelResultCard(data), t("btn-huckel"));
  bindHuckelInspector($("results"), data);
});

/* ------------------------------------------------------------------ retro */
tool("btn-retro", "Retrosynthesis", async (smiles) => {
  const data = await api("/api/retro", { input: { smiles } });
  showResult(retroResultCard(data), t("btn-retro"));
  bindRetroActions($("results"), async (smi) => {
    if (window.ketcher) await window.ketcher.setMolecule(smi);
  });
});

/* --------------------------------------------------------------- mechgen */
$("btn-mechgen").addEventListener("click", () => {
  selectTool("btn-mechgen", t("btn-mechgen"));
  const form = openForm([
    { name: "reagent", label: "Reagent (SMILES: [OH-], [O-]C(C)(C)C, O=[N+]=O, [BH4-], C[Mg]Br…)", value: "[OH-]" },
  ], t("btn-mechgen"), async (v) => {
    const smiles = await currentSmiles();
    const data = await api("/api/mechgen", { input: { smiles }, params: { reagent: v.reagent } });
    showResult(mechGenResultCard(data), t("btn-mechgen"));
    bindMechGenStepper($("results"), data.n_steps || 0, data.energy_profile || []);
  });
  const bar = document.createElement("div");
  bar.className = "stopcock-bar";
  REAGENT_PRESETS.forEach((p) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "micro-btn";
    b.textContent = p.label;
    b.addEventListener("click", () => {
      form.elements.reagent.value = p.smiles;
      form.requestSubmit();
    });
    bar.appendChild(b);
  });
  form.prepend(bar);
});

/* ----------------------------------------------------------------- search */
$("btn-search").addEventListener("click", () => {
  selectTool("btn-search", t("btn-search"));
  openForm([{ name: "query", label: "Substructure (SMILES, e.g. c1ccccc1)", value: "c1ccccc1" }],
    t("btn-search"), async (v) => {
      const smiles = await currentSmiles();
      const data = await api("/api/search", { input: { smiles }, params: { query: v.query } });
      showResult(`<div class="k">${escapeHtml(data.count)} / ${escapeHtml(data.library_size)}</div>` +
        data.hits.map((h) => `<div class="card">${molecule(h.drawing, h.smiles, h.name)}</div>`).join(""), t("btn-search"));
    });
});

initPanels(currentSmiles);

initExtras(async (smiles) => {
  const en = document.documentElement.lang === "en";
  clearError();
  if (!window.ketcher) {
    showError({ code: "UI", error: en ? "Editor not ready" : "Éditeur non prêt", hint: en ? "Try again in a few seconds." : "Réessayez dans quelques secondes." });
    return;
  }
  try {
    await window.ketcher.setMolecule(smiles);
    $("smiles-input").value = "";
  } catch (err) {
    showError({ code: "UI", error: en ? "Could not load molecule" : "Impossible de charger cette molécule", hint: String(err) });
  }
});
initBench();
initTheme();
initCustomizer();
initI18n();
initUiFx(async (smiles) => {
  if (!window.ketcher) return;
  await window.ketcher.setMolecule(smiles);
  $("smiles-input").value = "";
});
