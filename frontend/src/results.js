/** Analyse, predict and search results drawn as structures, not SMILES text. */
import { escapeHtml } from "./panels.js";
import { chem, conditions, RULE_TITLES } from "./chem.js";
import { t, getLang } from "./i18n.js";
import { toast } from "./ui-fx.js";

const LEVEL_FR = { high: "élevée", medium: "moyenne", low: "faible" };
const LEVEL_EN = { high: "high", medium: "medium", low: "low" };
const stale = () => `<span class="k">${getLang() === "en" ? "Drawing unavailable: restart the Python server." : "Dessin indisponible : redémarrez le serveur Python."}</span>`;
let radarUid = 0;

export function molecule(drawing, smiles, name) {
  return `<figure class="molecule"><div class="sheet" role="img" aria-label="${escapeHtml(name || drawing?.formula || smiles)}">${drawing?.svg || stale()}</div>
    <figcaption><span>${name ? `${escapeHtml(name)} ` : ""}<span class="formula">${escapeHtml(chem(drawing?.formula || ""))}</span></span>
    <button type="button" class="copy-smiles" data-smiles="${escapeHtml(smiles)}">${escapeHtml(t("copy-smiles"))}</button></figcaption></figure>`;
}

export function predictionCards(data) {
  const groups = new Map();
  for (const r of data.reactions) (groups.get(r.rule_id) || groups.set(r.rule_id, []).get(r.rule_id)).push(r);
  const en = getLang() === "en";
  const LEVEL = en ? LEVEL_EN : LEVEL_FR;
  return `<div class="k">${groups.size} ${en ? "possible reactions" : "réactions possibles"}</div>` + [...groups.values()].map((list) => {
    const first = list[0];
    return `<article class="card reaction-card"><h3>${escapeHtml(en ? first.rule_name : (RULE_TITLES[first.rule_id] || first.rule_name))}</h3>
      ${list.length > 1 ? `<p class="note">${list.length} ${en ? "possible products: rule does not rank selectivity." : "produits possibles : la règle ne dit pas lequel domine."}</p>` : ""}
      <div class="scheme">
        <div class="sheet">${data.reactant?.svg || stale()}</div>
        <div class="arrow">${escapeHtml(conditions(first.conditions))}</div>
        <div class="products">${list.map((r) => molecule(r.product, r.product_smiles)).join("")}</div>
      </div>
      <details><summary>${en ? "Source & confidence" : "Source et confiance"} (${LEVEL[first.confidence] || escapeHtml(first.confidence)})</summary>
        <p>${escapeHtml(first.source)}<br>${en ? "Rule" : "Règle"} : ${escapeHtml(first.rule_id)}</p></details></article>`;
  }).join("");
}

/** Render a 6-axis Lipinski/Veber Bioavailability Radar (hatched optimal zone + ringed vertices) + barcode QED meter. */
export function drugLikenessCard(dl) {
  if (!dl || !dl.radar_axes) return "";
  const cx = 110, cy = 96, R = 64;
  const axes = dl.radar_axes;
  const pt = (i, rFrac) => {
    const ang = -Math.PI / 2 + (i * 2 * Math.PI) / axes.length;
    return [cx + Math.cos(ang) * R * rFrac, cy + Math.sin(ang) * R * rFrac];
  };
  const poly = (rFrac) => axes.map((_, i) => pt(i, rFrac).map((v) => v.toFixed(1)).join(",")).join(" ");
  const molPts = axes.map((a, i) => pt(i, Math.min(a.ratio, 1.25)));
  const molPoly = molPts.map((p) => p.map((v) => v.toFixed(1)).join(",")).join(" ");
  const dots = molPts.map(([x, y]) =>
    `<circle class="radar-dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.4"/>`).join("");
  const spokes = axes.map((a, i) => {
    const [x, y] = pt(i, 1.0);
    const [lx, ly] = pt(i, 1.22);
    return `<line class="grid" x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}"/>` +
           `<text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="middle" class="nmr-tag">${escapeHtml(a.label)}</text>`;
  }).join("");

  const qedPct = Math.max(0, Math.min(100, Math.round((dl.qed || 0) * 100)));
  const totalTicks = 20;
  const activeTicks = Math.round((qedPct / 100) * totalTicks);
  const ticksHtml = Array.from({ length: totalTicks }, (_, i) =>
    `<span class="cf-tick${i < activeTicks ? " on" : ""}"></span>`).join("");
  const pid = `cf-rh-${++radarUid}`;

  return `<div class="dl-panel">
    <svg class="radar-svg" viewBox="0 0 220 192" role="img" aria-label="Lipinski / Veber Bioavailability Radar">
      <defs><pattern id="${pid}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <line x1="0" y1="0" x2="0" y2="6" stroke="var(--text)" stroke-width="1.4" stroke-opacity="0.16"/>
      </pattern></defs>
      <polygon class="radar-ring radar-hatch" fill="url(#${pid})" points="${poly(1.0)}"/>
      <polygon class="radar-ring" points="${poly(0.5)}"/>
      ${spokes}
      <polygon class="radar-mol" points="${molPoly}"/>
      ${dots}
    </svg>
    <div class="dl-meta">
      <div class="k">${escapeHtml(t("dl-title"))}</div>
      <div class="qed-head"><strong>${qedPct}%</strong><span class="qed-raw">QED ${escapeHtml(Number(dl.qed).toFixed(3))}</span></div>
      <div class="cf-tick-meter" role="img" aria-label="QED ${qedPct}%">${ticksHtml}</div>
      <div class="groups">
        <span class="pill ${dl.lipinski_pass ? "good" : "bad"}">Lipinski Ro5: ${dl.lipinski_pass ? "OK" : `${dl.lipinski_violations} ${t("dl-viol")}`}</span>
        <span class="pill ${dl.veber_pass ? "good" : "warn"}">Veber oral: ${dl.veber_pass ? "OK" : t("dl-out")}</span>
        <span class="pill ${dl.bbb_likely ? "info" : ""}">${t("dl-bbb")}: ${dl.bbb_likely ? t("dl-likely") : t("dl-low")}</span>
      </div>
    </div>
  </div>`;
}

document.addEventListener("click", async (ev) => {
  const button = ev.target.closest(".copy-smiles");
  if (!button) return;
  try {
    await navigator.clipboard.writeText(button.dataset.smiles);
    button.textContent = t("copied");
    toast(t("copied"), "good", 1800);
  } catch {
    button.textContent = button.dataset.smiles;
    toast(button.dataset.smiles, "info", 3500);
  }
});
