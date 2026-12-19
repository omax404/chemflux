/** Interactive Multi-Step Retrosynthesis & Disconnection Route Planner UI (v2.0.0). */
import { escapeHtml, badge } from "./panels.js";
import { molecule } from "./results.js";
import { getLang } from "./i18n.js";

function precursorTile(p) {
  const en = getLang() === "en";
  const bbPill = p.is_building_block
    ? `<span class="pill good">${en ? "Building block" : "Précurseur simple"}</span>`
    : `<span class="pill warn">${en ? "Complex" : "Complexe"} (${escapeHtml(p.heavy_atoms)} at.)</span>`;
  const subHtml = (p.next_steps || []).length
    ? `<details class="retro-sub"><summary>${en ? `Step 2: ${p.next_steps.length} disconnection(s)` : `Étape 2 : ${p.next_steps.length} déconnexion(s)`}</summary>
        ${p.next_steps.map((sr) => `<div class="retro-sub-step">
          <strong>${escapeHtml(sr.name)}</strong> <small>${escapeHtml(sr.reagents)}</small>
          <div class="src">${sr.precursors.map((sp) => `<code>${escapeHtml(sp.smiles)}</code>`).join(" + ")}</div>
        </div>`).join("")}</details>`
    : "";

  return `<div class="retro-prec">
    ${molecule(p.drawing, p.smiles)}
    <div class="groups">${bbPill}<span class="pill">${escapeHtml(p.mol_weight)} g/mol</span></div>
    <button type="button" class="micro-btn accent retro-load-btn" data-load-smiles="${escapeHtml(p.smiles)}">${en ? "Load in editor" : "Charger dans l'éditeur"}</button>
    ${subHtml}
  </div>`;
}

export function retroResultCard(data) {
  const en = getLang() === "en";
  if (!data.routes || !data.routes.length) {
    const emptyMsg = en
      ? "No retrosynthetic disconnection matched for this structure."
      : "Aucune déconnexion rétrosynthétique trouvée pour cette structure.";
    const emptyHint = en
      ? "Try a molecule with a functional group (ester, amide, ether, ketone, alcohol, biaryl, alkene, nitro, or halide)."
      : "Essayez une molécule portant une fonction (ester, amide, éther, cétone, alcool, biaryle, alcène, nitro ou halogénure).";
    return `<div class="card"><h3>${en ? "Retrosynthesis" : "Rétrosynthèse"}</h3>
      ${molecule(data.drawing, data.smiles)}
      <div class="src">${escapeHtml(emptyMsg)}</div>
      <div class="src">${escapeHtml(emptyHint)}</div></div>`;
  }

  const routeCards = data.routes.map((r, idx) => `
    <article class="retro-route">
      <div class="retro-head">
        <strong>#${idx + 1} ${escapeHtml(r.name)}</strong>
        <div class="groups">
          ${badge(r.confidence)}
          ${r.all_building_blocks ? `<span class="pill good">${en ? "1-step building blocks" : "1 étape vers précurseurs simples"}</span>` : ""}
          <span class="pill info">${en ? "Atom economy" : "Écon. atomes"} ${escapeHtml(r.atom_economy_pct)}%</span>
          <span class="pill">Δ${en ? "Complexity" : "Complexité"} ${r.complexity_drop >= 0 ? "−" : "+"}${escapeHtml(Math.abs(r.complexity_drop))}</span>
        </div>
      </div>
      <div class="retro-reagents"><strong>${en ? "Reagents" : "Réactifs"}:</strong> ${escapeHtml(r.reagents)} <small>${escapeHtml(r.conditions)}</small></div>
      <div class="retro-arrow" aria-hidden="true">${en ? "Disconnection" : "Déconnexion"}</div>
      <div class="retro-precs">${r.precursors.map(precursorTile).join("")}</div>
      <div class="src">${escapeHtml(r.source)}</div>
    </article>
  `).join("");

  return `<div class="card retro-workbench">
    <h3>${en ? "Retrosynthesis Planner" : "Planificateur de rétrosynthèse"}</h3>
    ${molecule(data.drawing, data.smiles)}
    <div class="groups">
      ${badge(data.confidence)}
      <span class="pill info">${escapeHtml(data.n_routes)} ${en ? "ranked route(s)" : "voie(s) classée(s)"}</span>
      ${data.is_building_block ? `<span class="pill good">${en ? "Simple target (≤ 8 heavy atoms)" : "Cible simple (≤ 8 atomes lourds)"}</span>` : ""}
    </div>
    ${routeCards}
    <div class="src">${escapeHtml(data.method || "")}</div>
  </div>`;
}

/** Bind "Load in editor" buttons on every precursor so users can walk the synthesis tree interactively. */
export function bindRetroActions(root, loadMolecule) {
  if (!root || typeof loadMolecule !== "function") return;
  root.querySelectorAll(".retro-load-btn").forEach((btn) => {
    btn.addEventListener("click", () => loadMolecule(btn.dataset.loadSmiles));
  });
}
