/** Analyse, predict and search results drawn as structures, not SMILES text. */
import { escapeHtml, badge } from "./panels.js";
import { chem, conditions, RULE_TITLES } from "./chem.js";

const LEVEL = { high: "élevée", medium: "moyenne", low: "faible" };
const stale = '<span class="k">Dessin indisponible : redémarrez le serveur Python.</span>';
export function molecule(drawing, smiles, name) {
  return `<figure class="molecule"><div class="sheet" role="img" aria-label="${escapeHtml(name || drawing?.formula || smiles)}">${drawing?.svg || stale}</div>
    <figcaption><span>${name ? `${escapeHtml(name)} · ` : ""}<span class="formula">${escapeHtml(chem(drawing?.formula || ""))}</span></span>
    <button type="button" class="copy-smiles" data-smiles="${escapeHtml(smiles)}">Copier SMILES</button></figcaption></figure>`;
}

export function predictionCards(data) {
  const groups = new Map();
  for (const r of data.reactions) (groups.get(r.rule_id) || groups.set(r.rule_id, []).get(r.rule_id)).push(r);
  return `<div class="k">${groups.size} réactions possibles</div>` + [...groups.values()].map((list) => {
    const first = list[0];
    return `<article class="card reaction-card"><h3>${escapeHtml(RULE_TITLES[first.rule_id] || first.rule_name)}</h3>
      ${list.length > 1 ? `<p class="note">${list.length} produits possibles : la règle ne dit pas lequel domine.</p>` : ""}
      <div class="scheme">
        <div class="sheet">${data.reactant?.svg || stale}</div>
        <div class="arrow">${escapeHtml(conditions(first.conditions))}</div>
        <div class="products">${list.map((r) => molecule(r.product, r.product_smiles)).join("")}</div>
      </div>
      <details><summary>Source et confiance (${LEVEL[first.confidence] || escapeHtml(first.confidence)})</summary>
        <p>${escapeHtml(first.source)}<br>Règle : ${escapeHtml(first.rule_id)}</p></details></article>`;
  }).join("");
}

document.addEventListener("click", async (ev) => {
  const button = ev.target.closest(".copy-smiles");
  if (!button) return;
  try { await navigator.clipboard.writeText(button.dataset.smiles); button.textContent = "Copié"; }
  catch { button.textContent = button.dataset.smiles; }
});
