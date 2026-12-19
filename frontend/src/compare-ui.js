/** Multi-molecule comparison (A vs B): overlaid bioavailability radar + descriptor diff table. */
import { escapeHtml } from "./panels.js";
import { formatUnit } from "./labels.js";
import { chem } from "./chem.js";
import { getLang } from "./i18n.js";

const COMPARE_KEYS = [
  ["molecular_weight", "MW", "MM"],
  ["logp", "log P", "log P"],
  ["tpsa", "TPSA", "TPSA"],
  ["hbd", "H-bond donors", "Donneurs H"],
  ["hba", "H-bond acceptors", "Accepteurs H"],
  ["rotatable_bonds", "Rotatable bonds", "Liaisons rotatives"],
  ["rings", "Rings", "Cycles"],
  ["fsp3", "Fsp³", "Fsp³"],
  ["molar_refractivity", "Molar refractivity", "Réfractivité molaire"],
  ["qed", "QED", "QED"],
  ["formal_charge", "Formal charge", "Charge formelle"],
];

let uid = 0;

function overlaidRadar(dlA, dlB, labelA, labelB) {
  if (!dlA?.radar_axes || !dlB?.radar_axes) return "";
  const cx = 110, cy = 96, R = 64;
  const axes = dlA.radar_axes;
  const pt = (i, rFrac) => {
    const ang = -Math.PI / 2 + (i * 2 * Math.PI) / axes.length;
    return [cx + Math.cos(ang) * R * rFrac, cy + Math.sin(ang) * R * rFrac];
  };
  const poly = (list) => list.map((a, i) => pt(i, Math.min(a.ratio, 1.25)).map((v) => v.toFixed(1)).join(",")).join(" ");
  const ring = (rFrac) => axes.map((_, i) => pt(i, rFrac).map((v) => v.toFixed(1)).join(",")).join(" ");
  const spokes = axes.map((a, i) => {
    const [x, y] = pt(i, 1.0);
    const [lx, ly] = pt(i, 1.23);
    return `<line class="grid" x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}"/>` +
      `<text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="middle" class="nmr-tag">${escapeHtml(a.label)}</text>`;
  }).join("");
  const pid = `cf-cmp-${++uid}`;
  return `<div class="cmp-radar-wrap">
    <svg class="radar-svg" viewBox="0 0 220 192" role="img" aria-label="Overlaid Bioavailability Radar">
      <defs><pattern id="${pid}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <line x1="0" y1="0" x2="0" y2="6" stroke="var(--text)" stroke-width="1.3" stroke-opacity="0.14"/>
      </pattern></defs>
      <polygon class="radar-ring" fill="url(#${pid})" points="${ring(1.0)}"/>
      <polygon class="radar-ring" points="${ring(0.5)}"/>
      ${spokes}
      <polygon class="cmp-poly-b" points="${poly(dlB.radar_axes)}"/>
      <polygon class="radar-mol" points="${poly(dlA.radar_axes)}"/>
    </svg>
    <div class="cmp-legend">
      <span class="cmp-key"><i class="cmp-sw cmp-sw-a"></i>${escapeHtml(labelA)}</span>
      <span class="cmp-key"><i class="cmp-sw cmp-sw-b"></i>${escapeHtml(labelB)}</span>
    </div>
  </div>`;
}

function fmtDelta(a, b) {
  const na = Number(a), nb = Number(b);
  if (!Number.isFinite(na) || !Number.isFinite(nb)) return "—";
  const d = nb - na;
  if (Math.abs(d) < 1e-6) return "0";
  const sign = d > 0 ? "+" : "";
  return `${sign}${Number(d.toPrecision(3))}`;
}

export function compareCard(resA, resB, nameA, nameB) {
  const en = getLang() === "en";
  const labelA = nameA || chem(resA.drawing?.formula || "A");
  const labelB = nameB || chem(resB.drawing?.formula || "B");

  const rows = COMPARE_KEYS.map(([key, enLbl, frLbl]) => {
    const eA = resA.envelope?.[key];
    const eB = resB.envelope?.[key];
    if (!eA && !eB) return "";
    const unit = formatUnit(eA?.units || eB?.units);
    const vA = eA?.value ?? "—";
    const vB = eB?.value ?? "—";
    const d = fmtDelta(vA, vB);
    return `<tr>
      <td class="k">${escapeHtml(en ? enLbl : frLbl)}${unit ? ` <span class="unit">${escapeHtml(unit)}</span>` : ""}</td>
      <td class="v">${escapeHtml(vA)}</td>
      <td class="v">${escapeHtml(vB)}</td>
      <td class="v cmp-delta">${escapeHtml(d)}</td>
    </tr>`;
  }).filter(Boolean).join("");

  return `<div class="card">
    <div class="cmp-sheets">
      <div class="cmp-box"><div class="cmp-tag">A: ${escapeHtml(labelA)}</div><div class="sheet">${resA.drawing?.svg || ""}</div></div>
      <div class="cmp-box"><div class="cmp-tag">B: ${escapeHtml(labelB)}</div><div class="sheet">${resB.drawing?.svg || ""}</div></div>
    </div>
    ${overlaidRadar(resA.drug_likeness, resB.drug_likeness, labelA, labelB)}
    <table class="prop-table cmp-table">
      <thead>
        <tr>
          <th class="k">${en ? "Property" : "Propriété"}</th>
          <th class="v">A</th>
          <th class="v">B</th>
          <th class="v">Δ (B−A)</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  </div>`;
}
