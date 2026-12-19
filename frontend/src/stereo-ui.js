/** Interactive CIP Stereochemistry (R/S, E/Z), Érythro/Thréo, Cram / Newman / Fischer UI (v3.1.0). */
import { escapeHtml, badge } from "./panels.js";
import { molecule } from "./results.js";

function cramSvg(proj) {
  if (proj.mode === "pair") {
    const c = proj.cram;
    return `<svg class="proj-svg" viewBox="0 0 220 155" role="img" aria-label="Représentation de Cram">
      <!-- Backbone zigzag in-plane -->
      <line class="p-bond" x1="42" y1="42" x2="80" y2="82" />
      <line class="p-bond" x1="80" y1="82" x2="140" y2="72" />
      <line class="p-bond" x1="140" y1="72" x2="178" y2="112" />
      <!-- Ca front wedge (down-left) & back dash (up-right) -->
      <polygon class="p-wedge" points="80,82 54,116 64,122" />
      <line class="p-dash" x1="80" y1="82" x2="96" y2="42" />
      <!-- Cb front wedge (up-right) & back dash (down-left) -->
      <polygon class="p-wedge" points="140,72 156,34 166,40" />
      <line class="p-dash" x1="140" y1="72" x2="124" y2="116" />
      <text class="p-txt" x="34" y="34" text-anchor="middle">${escapeHtml(c.a_plane)}</text>
      <text class="p-txt front" x="52" y="135" text-anchor="middle">${escapeHtml(c.a_front)}</text>
      <text class="p-txt back" x="98" y="34" text-anchor="middle">${escapeHtml(c.a_back)}</text>
      <text class="p-txt" x="184" y="126" text-anchor="middle">${escapeHtml(c.b_plane)}</text>
      <text class="p-txt front" x="166" y="28" text-anchor="middle">${escapeHtml(c.b_front)}</text>
      <text class="p-txt back" x="122" y="132" text-anchor="middle">${escapeHtml(c.b_back)}</text>
      <text class="p-sub" x="78" y="98" text-anchor="middle">${escapeHtml(proj.center_a.label)}(${escapeHtml(proj.center_a.cip)})</text>
      <text class="p-sub" x="142" y="62" text-anchor="middle">${escapeHtml(proj.center_b.label)}(${escapeHtml(proj.center_b.cip)})</text>
    </svg>`;
  }
  const c = proj.cram;
  return `<svg class="proj-svg" viewBox="0 0 200 155" role="img" aria-label="Représentation de Cram">
    <line class="p-bond" x1="100" y1="82" x2="100" y2="34" />
    <line class="p-bond" x1="100" y1="82" x2="152" y2="104" />
    <polygon class="p-wedge" points="100,82 54,114 64,122" />
    <line class="p-dash" x1="100" y1="82" x2="54" y2="62" />
    <text class="p-txt" x="100" y="24" text-anchor="middle">${escapeHtml(c.top)}</text>
    <text class="p-txt" x="164" y="110" text-anchor="start">${escapeHtml(c.plane_right)}</text>
    <text class="p-txt front" x="48" y="132" text-anchor="middle">${escapeHtml(c.front)}</text>
    <text class="p-txt back" x="42" y="60" text-anchor="end">${escapeHtml(c.back)}</text>
    <text class="p-sub" x="102" y="98" text-anchor="middle">${escapeHtml(proj.center_a.label)}(${escapeHtml(proj.center_a.cip)})</text>
  </svg>`;
}

function fischerSvg(proj) {
  const f = proj.fischer;
  if (proj.mode === "pair") {
    const sameLeft = f.a_left === f.b_left;
    const sameRight = f.a_right === f.b_right;
    return `<svg class="proj-svg" viewBox="0 0 200 165" role="img" aria-label="Projection de Fischer">
      <line class="p-bond" x1="100" y1="26" x2="100" y2="140" />
      <line class="p-bond" x1="56" y1="62" x2="144" y2="62" />
      <line class="p-bond" x1="56" y1="106" x2="144" y2="106" />
      <text class="p-txt" x="100" y="18" text-anchor="middle">${escapeHtml(f.top)}</text>
      <text class="p-txt" x="100" y="156" text-anchor="middle">${escapeHtml(f.bottom)}</text>
      <text class="p-txt ${sameLeft ? "front" : ""}" x="48" y="66" text-anchor="end">${escapeHtml(f.a_left)}</text>
      <text class="p-txt ${sameRight ? "front" : ""}" x="152" y="66" text-anchor="start">${escapeHtml(f.a_right)}</text>
      <text class="p-txt ${sameLeft ? "front" : ""}" x="48" y="110" text-anchor="end">${escapeHtml(f.b_left)}</text>
      <text class="p-txt ${sameRight ? "front" : ""}" x="152" y="110" text-anchor="start">${escapeHtml(f.b_right)}</text>
      <text class="p-sub" x="105" y="56">${escapeHtml(proj.center_a.cip)}</text>
      <text class="p-sub" x="105" y="100">${escapeHtml(proj.center_b.cip)}</text>
    </svg>`;
  }
  return `<svg class="proj-svg" viewBox="0 0 200 155" role="img" aria-label="Projection de Fischer">
    <line class="p-bond" x1="100" y1="30" x2="100" y2="126" />
    <line class="p-bond" x1="52" y1="78" x2="148" y2="78" />
    <text class="p-txt" x="100" y="20" text-anchor="middle">${escapeHtml(f.top)}</text>
    <text class="p-txt" x="100" y="142" text-anchor="middle">${escapeHtml(f.bottom)}</text>
    <text class="p-txt" x="44" y="82" text-anchor="end">${escapeHtml(f.a_left)}</text>
    <text class="p-txt" x="156" y="82" text-anchor="start">${escapeHtml(f.a_right)}</text>
    <text class="p-sub" x="106" y="72">${escapeHtml(proj.center_a.cip)}</text>
  </svg>`;
}

function newmanSvgMarkup(proj, angleDeg) {
  const cx = 100, cy = 80, r = 28, rOut = 58, rTxt = 70;
  const frontAngles = [-90, 30, 150];
  const frontLabels = [proj.newman.front.top, proj.newman.front.right, proj.newman.front.left];
  const rearLabels = [proj.newman.rear.top, proj.newman.rear.right, proj.newman.rear.left];

  const pt = (deg, rad) => {
    const a = (deg * Math.PI) / 180;
    return [cx + rad * Math.cos(a), cy + rad * Math.sin(a)];
  };

  const rearHtml = frontAngles.map((base, i) => {
    const a = base + angleDeg;
    const [x1, y1] = pt(a, r);
    const [x2, y2] = pt(a, rOut);
    const [tx, ty] = pt(a, rTxt);
    return `<line class="p-bond rear" x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" />
            <text class="p-txt back" x="${tx.toFixed(1)}" y="${(ty + 4).toFixed(1)}" text-anchor="middle">${escapeHtml(rearLabels[i])}</text>`;
  }).join("");

  const frontHtml = frontAngles.map((a, i) => {
    const [x2, y2] = pt(a, rOut - 4);
    const [tx, ty] = pt(a, rTxt - 4);
    return `<line class="p-bond" x1="${cx}" y1="${cy}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" />
            <text class="p-txt front" x="${tx.toFixed(1)}" y="${(ty + 4).toFixed(1)}" text-anchor="middle">${escapeHtml(frontLabels[i])}</text>`;
  }).join("");

  return `<circle class="p-circle" cx="${cx}" cy="${cy}" r="${r}" />${rearHtml}${frontHtml}<circle class="p-dot" cx="${cx}" cy="${cy}" r="2.8" />`;
}

function conformationLabel(deg) {
  const d = ((deg % 360) + 360) % 360;
  if (d <= 15 || d >= 345) return "Éclipsée totale (syn-périplanaire · 0°)";
  if (Math.abs(d - 180) <= 15) return "Décalée anti (180° · énergie minimale)";
  if (Math.abs(d - 60) <= 15 || Math.abs(d - 300) <= 15) return "Décalée gauche (60°)";
  if (Math.abs(d - 120) <= 15 || Math.abs(d - 240) <= 15) return "Éclipsée partielle (120°)";
  return `Intermédiaire (${d}°)`;
}

export function stereoResultCard(data) {
  const et = data.erythro_threo;
  const etBanner = et
    ? `<div class="inst-readout"><strong>${escapeHtml(et.classification)}</strong> · ${escapeHtml(et.bond_atoms)} — ${escapeHtml(et.explanation)}</div>`
    : "";

  const proj = data.projections;
  const projHtml = proj
    ? `<h4 class="st-sub">Projections stéréochimiques (Cram · Newman · Fischer)</h4>
       <div class="proj-grid">
         <div class="proj-card">
           <div class="proj-head">Cram <span class="src">▲ avant · ┅ arrière</span></div>
           ${cramSvg(proj)}
         </div>
         <div class="proj-card">
           <div class="proj-head">Newman <span class="src" data-nw-lbl>${escapeHtml(conformationLabel(proj.newman.default_angle))}</span></div>
           <svg class="proj-svg" data-nw-svg viewBox="0 0 200 160" role="img" aria-label="Projection de Newman">${newmanSvgMarkup(proj, proj.newman.default_angle)}</svg>
           <div class="nw-ctrl">
             <input type="range" class="stopcock-slider" data-nw-slider min="0" max="360" step="15" value="${proj.newman.default_angle}" aria-label="Angle dièdre Newman" />
             <div class="stopcock-bar">
               <button type="button" class="micro-btn" data-nw-set="0">0° Éclipsée</button>
               <button type="button" class="micro-btn" data-nw-set="60">60° Gauche</button>
               <button type="button" class="micro-btn accent" data-nw-set="180">180° Anti</button>
             </div>
           </div>
         </div>
         <div class="proj-card">
           <div class="proj-head">Fischer <span class="src">vertical arrière · horizontal avant</span></div>
           ${fischerSvg(proj)}
         </div>
       </div>`
    : "";

  const centersRows = (data.chiral_centers || []).map((c) => `
    <tr>
      <td><strong>${escapeHtml(c.symbol)}${escapeHtml(c.atom_idx)}</strong></td>
      <td><span class="pill ${c.assigned ? "info" : "warn"}">${escapeHtml(c.cip)}</span></td>
      <td>${c.neighbors.map((n, i) => `${i + 1}: ${escapeHtml(n.symbol)}${escapeHtml(n.atom_idx)}`).join(" · ")}</td>
    </tr>
  `).join("");

  const dbRows = (data.double_bonds || []).map((d) => `
    <tr>
      <td><strong>${escapeHtml(d.atoms)}</strong></td>
      <td><span class="pill ${d.assigned ? "info" : "warn"}">${escapeHtml(d.cip)}</span></td>
      <td>Double liaison stéréogène</td>
    </tr>
  `).join("");

  const tableHtml = (centersRows || dbRows)
    ? `<table class="env">
        <thead><tr><th>Centre / Liaison</th><th>CIP</th><th>Priorités / Type</th></tr></thead>
        <tbody>${centersRows}${dbRows}</tbody>
      </table>`
    : `<div class="src">Aucun centre chiral tétraédrique ni double liaison stéréogène E/Z détecté.</div>`;

  const isomersHtml = (data.isomers && data.isomers.length > 1)
    ? `<h4 class="st-sub">Stéréoisomères uniques (${escapeHtml(data.unique_isomers_count)} / ${escapeHtml(data.max_theoretical_isomers)} max théoriques${data.meso_isomers_count ? ` · dont ${escapeHtml(data.meso_isomers_count)} méso` : ""})</h4>
       <div class="retro-precs">
         ${data.isomers.map((iso) => `
           <div class="retro-prec">
             <div class="groups">
               <span class="pill ${iso.is_meso ? "warn" : "info"}">${escapeHtml(iso.cip_summary)}</span>
               <span class="pill">${escapeHtml(iso.relation)}</span>
             </div>
             ${molecule(iso.drawing, iso.smiles)}
             <button type="button" class="micro-btn" data-load-stereo="${escapeHtml(iso.smiles)}">Charger dans l'éditeur</button>
           </div>
         `).join("")}
       </div>`
    : "";

  return `<div class="card st-workbench">
    <h3>Stéréochimie CIP (R/S · E/Z · Cram · Newman · Fischer)</h3>
    <div class="groups">
      ${badge(data.confidence)}
      <span class="pill info">${escapeHtml(data.cip_summary)}</span>
      ${et ? `<span class="pill ${et.is_meso ? "warn" : "good"}">${escapeHtml(et.classification)}</span>` : ""}
      <span class="pill ${data.is_meso ? "warn" : "good"}">${escapeHtml(data.optical_status)}</span>
    </div>
    ${etBanner}
    <div class="kpi-strip">
      <div class="kpi-box"><div class="k">Centres chiraux</div><div class="v">${escapeHtml(data.n_chiral_centers)}</div></div>
      <div class="kpi-box"><div class="k">Liaisons E/Z</div><div class="v">${escapeHtml(data.n_stereo_double_bonds)}</div></div>
      <div class="kpi-box"><div class="k">Isomères uniques</div><div class="v">${escapeHtml(data.unique_isomers_count)} / ${escapeHtml(data.max_theoretical_isomers)}</div></div>
      <div class="kpi-box"><div class="k">Composés méso</div><div class="v">${escapeHtml(data.meso_isomers_count)}</div></div>
    </div>
    ${projHtml}
    ${tableHtml}
    ${isomersHtml}
    <div class="src">${escapeHtml(data.method || "")}</div>
    <div class="src">${escapeHtml(data.source || "")}</div>
  </div>`;
}

export function bindStereoActions(root, loadMolecule, data = null) {
  root?.querySelectorAll("[data-load-stereo]").forEach((btn) => {
    btn.addEventListener("click", () => loadMolecule(btn.dataset.loadStereo));
  });
  const proj = data?.projections;
  const svg = root?.querySelector("[data-nw-svg]");
  const slider = root?.querySelector("[data-nw-slider]");
  const lbl = root?.querySelector("[data-nw-lbl]");
  if (proj && svg && slider) {
    const update = (deg) => {
      const a = Number(deg);
      slider.value = String(a);
      svg.innerHTML = newmanSvgMarkup(proj, a);
      if (lbl) lbl.textContent = conformationLabel(a);
    };
    slider.addEventListener("input", () => update(slider.value));
    root.querySelectorAll("[data-nw-set]").forEach((b) => {
      b.addEventListener("click", () => update(b.dataset.nwSet));
    });
  }
}
