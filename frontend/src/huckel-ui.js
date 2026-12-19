/** Interactive Hückel Molecular Orbital (HMO) Energy Ladder & Orbital Coefficient Explorer (v2.0.0). */
import { escapeHtml, badge } from "./panels.js";
import { molecule } from "./results.js";

/** Group degenerate orbitals (|dE| < 1e-3) so they sit side-by-side like a Frost circle / textbook MO diagram. */
function groupLevels(orbitals) {
  const levels = [];
  for (const orb of orbitals) {
    const last = levels[levels.length - 1];
    if (last && Math.abs(last[0].energy_beta - orb.energy_beta) < 1e-3) {
      last.push(orb);
    } else {
      levels.push([orb]);
    }
  }
  return levels;
}

function moLadderSvg(data) {
  const orbitals = data.orbitals || [];
  if (!orbitals.length) return "";
  const W = 440, H = 240, padL = 54, padR = 24, padT = 22, padB = 20;
  // Energy E = alpha + x*beta with beta < 0 -> higher x is LOWER energy (bottom of plot)
  const xs = orbitals.map((o) => o.energy_beta);
  const xMin = Math.min(-2.2, ...xs) - 0.35;
  const xMax = Math.max(2.2, ...xs) + 0.35;
  const yOf = (x) => padT + ((x - xMin) / (xMax - xMin)) * (H - padT - padB);

  const yAlpha = yOf(0).toFixed(1);
  const levels = groupLevels(orbitals);
  const centerX = (padL + W - padR) / 2;

  const levelMarks = levels.map((grp) => {
    const k = grp.length;
    const barW = Math.min(64, Math.floor((W - padL - padR - 20) / k) - 10);
    const totalW = k * barW + (k - 1) * 14;
    const startX = centerX - totalW / 2;
    return grp.map((orb, idx) => {
      const x1 = startX + idx * (barW + 14);
      const x2 = x1 + barW;
      const mx = (x1 + x2) / 2;
      const y = yOf(orb.energy_beta);
      const cls = orb.tag === "HOMO" || orb.tag === "SOMO" ? "mo-bar homo"
        : orb.tag === "LUMO" ? "mo-bar lumo"
        : orb.occupancy > 0 ? "mo-bar occ" : "mo-bar unocc";
      const arrows = orb.occupancy === 2
        ? `<text x="${mx}" y="${(y - 3).toFixed(1)}" text-anchor="middle" class="mo-spin">↑↓</text>`
        : orb.occupancy === 1
        ? `<text x="${mx}" y="${(y - 3).toFixed(1)}" text-anchor="middle" class="mo-spin">↑</text>`
        : "";
      const tagTxt = orb.tag
        ? `<text x="${(x2 + 6).toFixed(1)}" y="${(y + 3).toFixed(1)}" class="mo-tag ${orb.tag.toLowerCase()}">${escapeHtml(orb.tag)}</text>`
        : "";
      const sign = orb.energy_beta >= 0 ? "+" : "−";
      const eLabel = `α ${sign} ${Math.abs(orb.energy_beta).toFixed(2)}β`;
      return `<g class="mo-hit" data-mo-idx="${orb.index - 1}" role="button" tabindex="0">
        <rect x="${(x1 - 4).toFixed(1)}" y="${(y - 10).toFixed(1)}" width="${(barW + 8).toFixed(1)}" height="20" fill="transparent"/>
        <line class="${cls}" x1="${x1.toFixed(1)}" y1="${y.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y.toFixed(1)}"/>
        ${arrows}${tagTxt}
        <title>ψ${orb.index} : ${eLabel} (${orb.occupancy} e⁻) — cliquer pour inspecter les coefficients</title>
      </g>`;
    }).join("");
  }).join("");

  return `<figure class="figure">
    <figcaption><span>Diagramme d'orbitales moléculaires π (cliquer un niveau pour voir ψₖ)</span>
      <button type="button" class="enlarge-btn">Agrandir</button></figcaption>
    <svg class="chart mo-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Diagramme énergétique Hückel">
      <line class="grid" x1="${padL}" y1="${yAlpha}" x2="${W - padR}" y2="${yAlpha}" stroke-dasharray="4 3"/>
      <text x="${padL - 6}" y="${(Number(yAlpha) + 3).toFixed(1)}" text-anchor="end">α (0)</text>
      <text x="${padL - 6}" y="${padT + 4}" text-anchor="end">α−2β</text>
      <text x="${padL - 6}" y="${H - padB}" text-anchor="end">α+2β</text>
      <line class="axis" x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}"/>
      ${levelMarks}
      <text x="12" y="${(padT + H - padB) / 2}" text-anchor="middle" transform="rotate(-90 12 ${(padT + H - padB) / 2})">Énergie (E)</text>
    </svg>
  </figure>`;
}

export function huckelResultCard(data) {
  if (!data.orbitals || !data.orbitals.length) {
    return `<div class="card"><h3>Orbitales moléculaires π (Hückel)</h3>
      ${molecule(data.drawing, data.smiles)}
      <div class="src">${escapeHtml(data.prediction?.reason || "Aucun système π conjugué détecté.")}</div></div>`;
  }

  const bondRows = (data.bonds || []).slice(0, 14).map((b) =>
    `<tr><td class="k">${escapeHtml(b.atoms[0])} — ${escapeHtml(b.atoms[1])}</td>
      <td class="v">${escapeHtml(b.pi_bond_order.toFixed(3))}</td></tr>`
  ).join("");

  const atomRows = (data.atoms || []).map((a) => {
    const qCls = a.net_pi_charge < -0.04 ? "good" : a.net_pi_charge > 0.04 ? "warn" : "";
    const qStr = `${a.net_pi_charge >= 0 ? "+" : ""}${a.net_pi_charge.toFixed(3)}`;
    return `<tr>
      <td class="k"><strong>${escapeHtml(a.label)}</strong> <small>${escapeHtml(a.role)}</small></td>
      <td class="v">${escapeHtml(a.pi_density.toFixed(3))} e⁻</td>
      <td class="v"><span class="pill ${qCls}">${escapeHtml(qStr)}</span></td>
    </tr>`;
  }).join("");

  return `<div class="card huckel-workbench">
    <h3>Orbitales moléculaires π (Hückel HMO)</h3>
    ${molecule(data.drawing, data.smiles)}
    <div class="groups">
      ${badge(data.confidence)}
      <span class="pill info">${escapeHtml(data.aromaticity)}</span>
      <span class="pill">${escapeHtml(data.n_pi_atoms)} atomes π · ${escapeHtml(data.n_pi_electrons)} e⁻</span>
    </div>

    <div class="kpi-strip">
      <div class="kpi-box"><div class="k">Gap HOMO–LUMO</div><div class="v">${data.homo_lumo_gap_beta !== null ? `${escapeHtml(data.homo_lumo_gap_beta)} |β| (${escapeHtml(data.homo_lumo_gap_eV)} eV)` : "—"}</div></div>
      <div class="kpi-box"><div class="k">λmax UV-Vis (π→π*)</div><div class="v">${data.uv_vis_lambda_max_nm ? `≈ ${escapeHtml(data.uv_vis_lambda_max_nm)} nm` : "—"}</div></div>
      <div class="kpi-box"><div class="k">Énergie délocalisation</div><div class="v">${escapeHtml(data.delocalization_energy_beta)} |β|</div></div>
      <div class="kpi-box"><div class="k">Énergie totale π</div><div class="v">${escapeHtml(data.n_pi_electrons)}α + ${escapeHtml(data.total_pi_energy_beta)}β</div></div>
    </div>

    ${moLadderSvg(data)}

    <div class="mo-inspector" data-role="mo-inspector"></div>

    <table><thead><tr><th>Atome π</th><th>Densité qᵢ</th><th>Charge nette Δqᵢ</th></tr></thead>
      <tbody>${atomRows}</tbody></table>
    ${bondRows ? `<details><summary>Ordres de liaison π de Coulson (${data.bonds.length} liaisons)</summary>
      <table><thead><tr><th>Liaison</th><th>Ordre pᵢⱼ</th></tr></thead><tbody>${bondRows}</tbody></table></details>` : ""}
    <div class="src">${escapeHtml(data.disclaimer || "")}</div>
    <div class="src">${escapeHtml(data.source || "")}</div>
  </div>`;
}

/** Bind interactive MO level click inspector showing signed atomic orbital coefficients c_ik. */
export function bindHuckelInspector(root, data) {
  const wb = root?.querySelector(".huckel-workbench");
  const panel = wb?.querySelector('[data-role="mo-inspector"]');
  if (!wb || !panel || !data?.orbitals?.length) return;

  const hits = wb.querySelectorAll(".mo-hit");
  const atoms = data.atoms || [];

  function showOrbital(idx) {
    const orb = data.orbitals[idx];
    if (!orb) return;
    hits.forEach((h) => h.classList.toggle("active", Number(h.dataset.moIdx) === idx));
    const sign = orb.energy_beta >= 0 ? "+" : "−";
    const bars = atoms.map((a, i) => {
      const c = orb.coefficients[i] || 0;
      const pct = Math.min(100, Math.round(Math.abs(c) * 100));
      const pos = c >= 0;
      return `<div class="coeff-row">
        <span class="coeff-lbl">${escapeHtml(a.label)}</span>
        <div class="coeff-track">
          <div class="coeff-bar ${pos ? "pos" : "neg"}" style="width:${pct}%"></div>
        </div>
        <span class="coeff-val">${pos ? "+" : ""}${c.toFixed(3)}</span>
      </div>`;
    }).join("");

    panel.innerHTML = `<div class="inst-readout">
      ψ${orb.index}${orb.tag ? ` (${escapeHtml(orb.tag)})` : ""}  ·  E = α ${sign} ${Math.abs(orb.energy_beta).toFixed(4)}β  ·  ${orb.occupancy} e⁻
    </div><div class="coeff-grid">${bars}</div>`;
  }

  hits.forEach((h) => {
    const idx = Number(h.dataset.moIdx);
    h.addEventListener("click", () => showOrbital(idx));
    h.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); showOrbital(idx); }
    });
  });

  // Default to HOMO (or SOMO)
  const defaultIdx = Math.max(0, data.orbitals.findIndex((o) => o.tag === "HOMO" || o.tag === "SOMO"));
  showOrbital(defaultIdx);
}
