/** ChemFlux Universal — main UI logic (plain ES module).
 *  Editor: Ketcher (bundled locally). Viewer: 3Dmol (bundled locally).
 *  All analysis happens through the local Flask API — no network calls. */
import "@fontsource/ibm-plex-sans/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-500.css";
import "@fontsource/ibm-plex-sans/latin-600.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import { api } from "./api.js";
import { load3D, show3D, toggleSpin, playFrames } from "./viewer3d.js";
import {
  initPanels, selectTool, openForm, showResult, showError, clearError,
  envelopeTable, escapeHtml, badge,
} from "./panels.js";
import { lineChart } from "./charts.js";
import { molecule, predictionCards } from "./results.js";
import { MOLECULES } from "./catalog.js";
import { GROUP } from "./labels.js";
import { initTheme } from "./theme.js";
import { initExtras } from "./extras.js";
import { initBench } from "./bench.js";
import { initTp } from "./tp.js";
import { initMech } from "./mech.js";

/* The structure editor is the heaviest part of the app (about 29 MB). It loads in the
   background after first paint so the rest of the UI is usable immediately. */
const editorRoot = document.getElementById("ketcher-root");
editorRoot.innerHTML = '<div class="editor-skeleton" role="status"><div class="spin"></div>' +
  '<span>Chargement de l\u2019\u00e9diteur de structures\u2026</span></div>';
window.addEventListener("ketcher-ready", () => editorRoot.querySelector(".editor-skeleton")?.remove(), { once: true });
import("./ketcher-island.jsx")
  .then((m) => m.mountKetcher(editorRoot))
  .catch((err) => {
    editorRoot.innerHTML = '<div class="editor-skeleton"><span>\u00c9diteur indisponible</span></div>';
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
api("/api/health")
  .then((h) => {
    const el = $("health");
    el.textContent = "Serveur connecté";
    el.title = `Version ${h.version}, ${h.reaction_rules} règles de réaction`;
    el.classList.remove("bad");
  })
  .catch(() => {
    const el = $("health");
    el.textContent = "Serveur hors ligne";
    el.classList.add("bad");
  });

/* ------------------------------------------------------------- smiles flow */
/** A library name ("aspirin") is accepted as well as SMILES. */
const byName = (text) => MOLECULES.find((m) => m.name.toLowerCase() === text.toLowerCase())?.smiles || text;

async function currentSmiles() {
  const typed = $("smiles-input").value.trim();
  if (typed) return byName(typed);
  if (!window.ketcher) throw { error: "éditeur non prêt", code: "UI",
    hint: "Attendez la fin du chargement de l'éditeur." };
  const smiles = await window.ketcher.getSmiles();
  if (!smiles || !smiles.trim()) throw { error: "aucune molécule", code: "UI",
    hint: "Dessinez une molécule ou saisissez un nom ou un SMILES." };
  return smiles.trim();
}

/* Load puts the molecule on the canvas, then clears the box so that later
   edits to the drawing are what the tools analyse. */
async function loadTyped() {
  const typed = $("smiles-input").value.trim();
  if (!typed || !window.ketcher) return;
  clearError();
  try {
    await window.ketcher.setMolecule(byName(typed));
    $("smiles-input").value = "";
  } catch (err) { showError({ code: "UI", error: "impossible de charger cette molécule", hint: String(err) }); }
}
$("btn-load").addEventListener("click", loadTyped);
$("smiles-input").addEventListener("keydown", (ev) => {
  if (ev.key === "Enter") loadTyped();
});

/** Tools that run as soon as they are picked. */
function tool(id, title, run) {
  $(id).addEventListener("click", async () => {
    selectTool(id, title);
    try { await run(await currentSmiles()); } catch (err) { showError(err); }
  });
}

/* ----------------------------------------------------------------- analyse */
tool("btn-analyse", "Analyse", async (smiles) => {
  const data = await api("/api/analyse", { input: { smiles } });
  showResult(`
    <div class="card">
      ${molecule(data.drawing, data.smiles)}
      ${envelopeTable(data.envelope)}
      <div class="groups">${data.functional_groups
        .map((g) => `<span class="group-chip">${escapeHtml(GROUP[g.group.replace(/_/g, " ")] || g.group)} ×${escapeHtml(g.count)}</span>`)
        .join("") || '<span class="src">aucun groupe fonctionnel courant</span>'}</div>
      ${data.warnings.map((w) => `<div class="src">Attention : ${escapeHtml(w)}</div>`).join("")}
    </div>`, "Analyse");
});

/* --------------------------------------------------------------------- 3d */
tool("btn-3d", "Vue 3D", async (smiles) => {
  const [data] = await Promise.all([api("/api/3d", { input: { smiles } }), load3D()]);
  $("modal-3d").showModal();
  show3D($("viewer-3d"), data.molblock,
    `E = ${data.energy_kcal_per_mol} kcal/mol · ${data.method} · confiance ${data.envelope.confidence}`);
});

let animTimer = null;
function stopAnimation() {
  if (animTimer) { clearInterval(animTimer); animTimer = null; }
}
$("btn-close-3d").addEventListener("click", () => $("modal-3d").close());
$("modal-3d").addEventListener("close", stopAnimation); // also covers Esc
$("btn-spin").addEventListener("click", () => { stopAnimation(); toggleSpin(); });

function torsionCard(data) {
  return `<div class="card"><h3>Balayage de torsion</h3>
    ${lineChart({ title: "Énergie relative selon l'angle dièdre", xLabel: "Angle dièdre (°)", yLabel: "Énergie (kcal/mol)",
      series: [{ points: data.frames.map((f) => [f.dihedral_deg, f.energy_relative_kcal_per_mol])
        .sort((a, b) => a[0] - b[0]), line: true }] })}
    <div class="src">atomes du dièdre ${escapeHtml(data.dihedral_atoms.join("-"))} ·
    minimum à ${escapeHtml(data.minimum_deg)}° · ${escapeHtml(data.method)}</div></div>`;
}

tool("btn-torsion", "Énergie de torsion", async (smiles) => {
  const data = await api("/api/3d/scan", { input: { smiles }, params: { steps: 24 } });
  showResult(torsionCard(data), "Torsion");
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
    showResult(torsionCard(data), "Torsion");
  } catch (err) { $("modal-3d").close(); showError(err); }
});

/* ---------------------------------------------------------------- predict */
tool("btn-predict", "Réactions possibles", async (smiles) => {
  const data = await api("/api/predict", { input: { smiles } });
  if (!data.reactions.length) {
    showResult(`<div class="card"><div class="src">Aucune réaction prédite. ${escapeHtml(data.reason || "Aucune règle ne s'applique.")}</div></div>`, "Réactions");
    return;
  }
  showResult(predictionCards(data), "Réactions possibles");
});

/* ----------------------------------------------------------------- search */
$("btn-search").addEventListener("click", () => {
  selectTool("btn-search", "Bibliothèque");
  openForm([{ name: "query", label: "Motif à rechercher (SMILES ; c1ccccc1 = benzène)", value: "c1ccccc1" }],
    "Rechercher", async (v) => {
      const smiles = await currentSmiles();
      const data = await api("/api/search", { input: { smiles }, params: { query: v.query } });
      showResult(`<div class="k">${escapeHtml(data.count)} résultat(s) sur ${escapeHtml(data.library_size)} molécules</div>` +
        data.hits.map((h) => `<div class="card">${molecule(h.drawing, h.smiles, h.name)}</div>`).join(""), "Bibliothèque");
    });
});

initPanels(currentSmiles);

initExtras(async (smiles) => {
  clearError();
  if (!window.ketcher) {
    showError({ code: "UI", error: "éditeur non prêt", hint: "Réessayez dans quelques secondes." });
    return;
  }
  try {
    await window.ketcher.setMolecule(smiles);
    $("smiles-input").value = "";
  } catch (err) { showError({ code: "UI", error: "impossible de charger cette molécule", hint: String(err) }); }
});
initBench();
initTheme();
initTp();
initMech();
