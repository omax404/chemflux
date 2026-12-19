/** Multi-Modal Spectroscopy Workbench (v1.1.0): Live Oscilloscope Crosshair + Peak-Locking on IR, 1H NMR, and MS. */
import { escapeHtml, badge, learnButton } from "./panels.js";
import { molecule } from "./results.js";

/** Render an inverted-wavenumber IR transmittance spectrum with live crosshair layer. */
export function irSpectrumSvg(spectrum, bands) {
  if (!spectrum || !spectrum.length) return "";
  const W = 540, H = 220, padL = 44, padR = 16, padT = 18, padB = 34;
  const xMin = 4000, xMax = 400;
  const xOf = (nu) => padL + ((xMin - nu) / (xMin - xMax)) * (W - padL - padR);
  const yOf = (t) => padT + ((100 - t) / 100) * (H - padT - padB);

  const path = spectrum
    .map(([nu, t], i) => `${i === 0 ? "M" : "L"}${xOf(nu).toFixed(1)},${yOf(t).toFixed(1)}`)
    .join(" ");

  const xTicks = [4000, 3500, 3000, 2500, 2000, 1500, 1000, 500];
  const yTicks = [0, 25, 50, 75, 100];

  const grid = [
    ...xTicks.map((nu) => {
      const x = xOf(nu).toFixed(1);
      return `<line class="grid" x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}"/>` +
             `<text x="${x}" y="${H - padB + 14}" text-anchor="middle">${nu}</text>`;
    }),
    ...yTicks.map((t) => {
      const y = yOf(t).toFixed(1);
      return `<line class="grid" x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}"/>` +
             `<text x="${padL - 6}" y="${(Number(y) + 3).toFixed(1)}" text-anchor="end">${t}</text>`;
    }),
  ].join("");

  const fpX = xOf(1500).toFixed(1);
  const fpW = (W - padR - Number(fpX)).toFixed(1);

  const markers = (bands || []).slice(0, 10).map((b) => {
    const x = xOf(b.peak_cm1).toFixed(1);
    return `<line class="marker" x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}">` +
           `<title>${escapeHtml(b.group_name)} (${b.peak_cm1} cm⁻¹)</title></line>`;
  }).join("");

  return `<figure class="figure" data-spec="ir">
    <figcaption><span>Spectre IR synthétique (%T vs ν̃)</span>
      <button type="button" class="enlarge-btn">Agrandir</button></figcaption>
    <div class="inst-readout" data-readout="ir">Survolez le spectre ou une bande pour verrouiller la mesure</div>
    <svg class="chart live-spec" data-spec-svg="ir" viewBox="0 0 ${W} ${H}" role="img" aria-label="Spectre infrarouge synthétique">
      <rect x="${fpX}" y="${padT}" width="${fpW}" height="${H - padT - padB}" fill="currentColor" opacity="0.04"/>
      ${grid}
      ${markers}
      <rect class="axis" x="${padL}" y="${padT}" width="${W - padL - padR}" height="${H - padT - padB}"/>
      <path class="curve" d="${path}"/>
      <line class="crosshair-x hidden" x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}"/>
      <circle class="crosshair-dot hidden" cx="${padL}" cy="${padT}" r="4"/>
      <text x="${(padL + W - padR) / 2}" y="${H - 4}" text-anchor="middle">Nombre d'onde ν̃ (cm⁻¹)</text>
      <text x="12" y="${(padT + H - padB) / 2}" text-anchor="middle" transform="rotate(-90 12 ${(padT + H - padB) / 2})">Transmittance (%T)</text>
    </svg>
  </figure>`;
}

/** Render an inverted chemical-shift 1H NMR spectrum (12 -> 0 ppm) with live crosshair layer. */
export function nmrSpectrumSvg(spectrum, signals) {
  if (!spectrum || !spectrum.length) return "";
  const W = 540, H = 220, padL = 38, padR = 16, padT = 22, padB = 34;
  const xMin = 12.0, xMax = 0.0;
  const xOf = (ppm) => padL + ((xMin - ppm) / (xMin - xMax)) * (W - padL - padR);
  const yOf = (v) => padT + ((105 - v) / 105) * (H - padT - padB);

  const path = spectrum
    .map(([ppm, v], i) => `${i === 0 ? "M" : "L"}${xOf(ppm).toFixed(1)},${yOf(v).toFixed(1)}`)
    .join(" ");

  const xTicks = [12, 10, 8, 6, 4, 2, 0];
  const grid = xTicks.map((ppm) => {
    const x = xOf(ppm).toFixed(1);
    return `<line class="grid" x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}"/>` +
           `<text x="${x}" y="${H - padB + 14}" text-anchor="middle">${ppm}</text>`;
  }).join("");

  const labels = (signals || []).slice(0, 8).map((s) => {
    const x = xOf(s.shift_ppm).toFixed(1);
    return `<line class="marker" x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}">` +
           `<title>${escapeHtml(s.group_name)} · δ ${s.shift_ppm} ppm (${s.integration}H, ${s.multiplicity})</title></line>` +
           `<text x="${x}" y="${padT - 5}" text-anchor="middle" class="nmr-tag">${s.integration}H (${escapeHtml(s.multiplicity)})</text>`;
  }).join("");

  return `<figure class="figure" data-spec="hnmr">
    <figcaption><span>Spectre ¹H RMN synthétique (400 MHz, 12 → 0 ppm)</span>
      <button type="button" class="enlarge-btn">Agrandir</button></figcaption>
    <div class="inst-readout" data-readout="hnmr">Survolez le spectre ou un signal pour lire δ (ppm) et multiplicité</div>
    <svg class="chart live-spec" data-spec-svg="hnmr" viewBox="0 0 ${W} ${H}" role="img" aria-label="Spectre RMN du proton synthétique">
      ${grid}
      ${labels}
      <rect class="axis" x="${padL}" y="${padT}" width="${W - padL - padR}" height="${H - padT - padB}"/>
      <path class="curve" d="${path}"/>
      <line class="crosshair-x hidden" x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}"/>
      <circle class="crosshair-dot hidden" cx="${padL}" cy="${padT}" r="4"/>
      <text x="${(padL + W - padR) / 2}" y="${H - 4}" text-anchor="middle">Déplacement chimique δ (ppm)</text>
      <text x="12" y="${(padT + H - padB) / 2}" text-anchor="middle" transform="rotate(-90 12 ${(padT + H - padB) / 2})">Intensité rel.</text>
    </svg>
  </figure>`;
}

/** Render an HRMS / EI-MS stick-plot mass spectrum with live crosshair layer. */
export function msSpectrumSvg(ms) {
  const sticks = ms?.sticks || [];
  if (!sticks.length) return "";
  const W = 540, H = 220, padL = 44, padR = 18, padT = 22, padB = 34;
  const maxMz = Math.max(50, Math.ceil((ms.monoisotopic_mass + 12) / 10) * 10);
  const xOf = (mz) => padL + (mz / maxMz) * (W - padL - padR);
  const yOf = (pct) => padT + ((105 - pct) / 105) * (H - padT - padB);
  const baseY = yOf(0).toFixed(1);

  const step = maxMz <= 100 ? 20 : maxMz <= 250 ? 50 : 100;
  const xTicks = [];
  for (let m = 0; m <= maxMz; m += step) xTicks.push(m);
  const yTicks = [0, 25, 50, 75, 100];

  const grid = [
    ...xTicks.map((m) => {
      const x = xOf(m).toFixed(1);
      return `<line class="grid" x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}"/>` +
             `<text x="${x}" y="${H - padB + 14}" text-anchor="middle">${m}</text>`;
    }),
    ...yTicks.map((t) => {
      const y = yOf(t).toFixed(1);
      return `<line class="grid" x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}"/>` +
             `<text x="${padL - 6}" y="${(Number(y) + 3).toFixed(1)}" text-anchor="end">${t}</text>`;
    }),
  ].join("");

  const bars = sticks.map((s) => {
    const x = xOf(s.mz).toFixed(1);
    const y = yOf(s.intensity_pct).toFixed(1);
    const cls = s.kind === "isotope" ? "stick-iso" : "stick-frag";
    const lbl = s.intensity_pct >= 30
      ? `<text x="${x}" y="${(Number(y) - 4).toFixed(1)}" text-anchor="middle" class="nmr-tag">${Math.round(s.mz)}</text>`
      : "";
    return `<line class="${cls}" x1="${x}" y1="${baseY}" x2="${x}" y2="${y}">` +
           `<title>m/z ${s.mz} (${s.intensity_pct}%) — ${escapeHtml(s.label)}</title></line>${lbl}`;
  }).join("");

  return `<figure class="figure" data-spec="ms">
    <figcaption><span>Spectre de masse (amas isotopique exact + clivages EI-MS)</span>
      <button type="button" class="enlarge-btn">Agrandir</button></figcaption>
    <div class="inst-readout" data-readout="ms">Survolez le spectre ou un pic m/z pour lire l'attribution</div>
    <svg class="chart live-spec" data-spec-svg="ms" data-max-mz="${maxMz}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Spectre de masse">
      ${grid}
      ${bars}
      <rect class="axis" x="${padL}" y="${padT}" width="${W - padL - padR}" height="${H - padT - padB}"/>
      <line class="crosshair-x hidden" x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}"/>
      <circle class="crosshair-dot hidden" cx="${padL}" cy="${baseY}" r="4"/>
      <text x="${(padL + W - padR) / 2}" y="${H - 4}" text-anchor="middle">Rapport masse / charge (m/z)</text>
      <text x="12" y="${(padT + H - padB) / 2}" text-anchor="middle" transform="rotate(-90 12 ${(padT + H - padB) / 2})">Intensité (%)</text>
    </svg>
  </figure>`;
}

function irTabBody(ir) {
  if (!ir?.bands?.length) {
    return `<div class="src">${escapeHtml(ir?.prediction?.reason || "Aucune bande IR caractéristique détectée.")}</div>`;
  }
  const rows = ir.bands.map((b, idx) =>
    `<tr data-peak-kind="ir" data-peak-idx="${idx}" data-peak-x="${b.peak_cm1}">
      <td class="k">${escapeHtml(b.group_name)}<br><small>${escapeHtml(b.mode)}</small></td>
      <td class="v">${escapeHtml(b.range_cm1[0])}–${escapeHtml(b.range_cm1[1])} cm⁻¹</td>
      <td class="v">${escapeHtml(b.intensity)} · ${escapeHtml(b.shape)}</td>
    </tr>`
  ).join("");
  return `<div class="groups">${badge(ir.confidence)}<span class="pill info">${escapeHtml(ir.n_bands)} bande(s) détectée(s)</span></div>
    ${irSpectrumSvg(ir.spectrum, ir.bands)}
    <table><thead><tr><th>Groupe / Vibration</th><th>Plage</th><th>Allure</th></tr></thead>
      <tbody>${rows}</tbody></table>
    <div class="src">${escapeHtml(ir.disclaimer || "")}</div>
    <div class="src">${escapeHtml(ir.source || "")}</div>`;
}

function nmrTabBody(nmr) {
  if (!nmr?.signals?.length) {
    return `<div class="src">${escapeHtml(nmr?.prediction?.reason || "Aucun proton (¹H) dans cette molécule.")}</div>`;
  }
  const rows = nmr.signals.map((s, idx) =>
    `<tr data-peak-kind="hnmr" data-peak-idx="${idx}" data-peak-x="${s.shift_ppm}">
      <td class="v">${escapeHtml(s.shift_ppm.toFixed(2))} ppm</td>
      <td class="v">${escapeHtml(s.integration)}H · <strong>${escapeHtml(s.multiplicity)}</strong></td>
      <td class="k">${escapeHtml(s.group_name)}<br><small>${escapeHtml(s.range_ppm[0])}–${escapeHtml(s.range_ppm[1])} ppm</small></td>
    </tr>`
  ).join("");
  return `<div class="groups">${badge(nmr.confidence)}
      <span class="pill info">${escapeHtml(nmr.n_signals)} signal(aux) · ${escapeHtml(nmr.total_protons)}H total</span>
      <span class="pill">400 MHz</span></div>
    ${nmrSpectrumSvg(nmr.spectrum, nmr.signals)}
    <table><thead><tr><th>δ (ppm)</th><th>Intégr. / Mult.</th><th>Environnement</th></tr></thead>
      <tbody>${rows}</tbody></table>
    <div class="src">${escapeHtml(nmr.disclaimer || "")}</div>
    <div class="src">${escapeHtml(nmr.source || "")}</div>`;
}

function msTabBody(ms) {
  if (!ms) return `<div class="src">Données MS indisponibles.</div>`;
  const isoRows = (ms.isotopes || []).map((p, idx) =>
    `<tr data-peak-kind="ms" data-peak-x="${p.mz}" data-peak-y="${p.intensity_pct}" data-peak-label="${escapeHtml(p.label)}">
      <td class="k">${escapeHtml(p.label)}</td><td class="v">${escapeHtml(p.mz.toFixed(4))}</td><td class="v">${escapeHtml(p.intensity_pct.toFixed(2))} %</td>
    </tr>`
  ).join("");
  const fragRows = (ms.fragments || []).map((f) =>
    `<tr data-peak-kind="ms" data-peak-x="${f.mz}" data-peak-y="${f.intensity_pct}" data-peak-label="${escapeHtml(f.assignment)}">
      <td class="v">${escapeHtml(f.mz.toFixed(2))}</td><td class="v">${escapeHtml(f.intensity_pct)} %</td><td class="k">${escapeHtml(f.assignment)}</td>
    </tr>`
  ).join("");
  return `<div class="groups">${badge(ms.confidence)}
      <span class="pill info">${escapeHtml(ms.formula)}</span>
      <span class="pill">DBE / IHD = ${escapeHtml(ms.dbe)}</span></div>
    <div class="kpi-strip">
      <div class="kpi-box"><div class="k">Masse exacte (M)</div><div class="v">${escapeHtml(ms.monoisotopic_mass.toFixed(4))} Da</div></div>
      <div class="kpi-box"><div class="k">[M + H]⁺ (ESI+)</div><div class="v">${escapeHtml(ms.adducts["[M+H]+"].toFixed(4))}</div></div>
      <div class="kpi-box"><div class="k">[M + Na]⁺</div><div class="v">${escapeHtml(ms.adducts["[M+Na]+"].toFixed(4))}</div></div>
      <div class="kpi-box"><div class="k">[M − H]⁻ (ESI−)</div><div class="v">${escapeHtml(ms.adducts["[M-H]-"].toFixed(4))}</div></div>
    </div>
    <div class="src">${escapeHtml(ms.nitrogen_rule)}</div>
    ${msSpectrumSvg(ms)}
    <table><thead><tr><th>Pic isotopique</th><th>m/z exact</th><th>Intensité rel.</th></tr></thead>
      <tbody>${isoRows}</tbody></table>
    ${fragRows ? `<table><thead><tr><th>Fragment m/z</th><th>Int.</th><th>Attribution EI-MS</th></tr></thead><tbody>${fragRows}</tbody></table>` : ""}
    <div class="src">${escapeHtml(ms.source || "")}</div>`;
}

/** Render an inverted 220 -> 0 ppm 13C / DEPT-135 stick spectrometer. */
export function c13SpectrumSvg(c13) {
  const signals = c13?.signals || [];
  if (!signals.length) return "";
  const W = 540, H = 220, padL = 38, padR = 16, padT = 22, padB = 34;
  const xOf = (ppm) => padL + ((220 - ppm) / 220) * (W - padL - padR);
  const baseY = 126;
  const upY = 34;
  const downY = 180;

  const xTicks = [220, 200, 180, 160, 140, 120, 100, 80, 60, 40, 20, 0];
  const grid = xTicks.map((ppm) => {
    const x = xOf(ppm).toFixed(1);
    return `<line class="grid" x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}"/>` +
           `<text x="${x}" y="${H - padB + 14}" text-anchor="middle">${ppm}</text>`;
  }).join("");

  const sticks = signals.map((s, i) => {
    const x = xOf(s.shift_ppm).toFixed(1);
    const h = Math.min(86, 54 + s.count * 12);
    const yUp = (baseY - h).toFixed(1);
    const yDown = (baseY + Math.min(50, h * 0.6)).toFixed(1);
    return `<line class="c13-stick" data-c13-idx="${i}" data-phase="${s.dept135_phase}" data-yup="${yUp}" data-ydown="${yDown}" x1="${x}" y1="${baseY}" x2="${x}" y2="${yUp}">` +
           `<title>δ ${s.shift_ppm} ppm · ${escapeHtml(s.carbon_type)} (${s.count}C) — ${escapeHtml(s.group_name)}</title></line>`;
  }).join("");

  return `<figure class="figure" data-spec="c13">
    <figcaption><span>Spectre ¹³C RMN (100 MHz, 220 → 0 ppm)</span>
      <span class="dept-switch">
        <button type="button" class="micro-btn accent" data-c13-mode="bb">¹³C {¹H}</button>
        <button type="button" class="micro-btn" data-c13-mode="dept135">DEPT-135</button>
      </span></figcaption>
    <div class="inst-readout" data-readout="c13">Survolez le spectre ou un carbone · Basculez en DEPT-135 pour inverser les CH₂ et masquer les C quat.</div>
    <svg class="chart live-spec" data-spec-svg="c13" viewBox="0 0 ${W} ${H}" role="img" aria-label="Spectre RMN du carbone 13">
      ${grid}
      <line class="axis" x1="${padL}" y1="${baseY}" x2="${W - padR}" y2="${baseY}"/>
      ${sticks}
      <rect class="axis" x="${padL}" y="${padT}" width="${W - padL - padR}" height="${H - padT - padB}"/>
      <line class="crosshair-x hidden" x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}"/>
      <circle class="crosshair-dot hidden" cx="${padL}" cy="${baseY}" r="4"/>
      <text x="${(padL + W - padR) / 2}" y="${H - 4}" text-anchor="middle">Déplacement chimique δ ¹³C (ppm)</text>
      <text x="12" y="${upY + 30}" text-anchor="middle" class="nmr-tag">CH/CH₃</text>
      <text x="12" y="${downY - 12}" text-anchor="middle" class="nmr-tag">CH₂</text>
    </svg>
  </figure>`;
}

function c13TabBody(c13) {
  if (!c13?.signals?.length) {
    return `<div class="src">${escapeHtml(c13?.prediction?.reason || "Aucun carbone (¹³C) dans cette molécule.")}</div>`;
  }
  const dc = c13.dept_counts || {};
  const phaseLabel = (p) => (p === 1 ? "↑ (+)" : p === -1 ? "↓ (−)" : "absent (C quat.)");
  const rows = c13.signals.map((s, idx) =>
    `<tr data-peak-kind="c13" data-peak-idx="${idx}" data-peak-x="${s.shift_ppm}">
      <td class="v">${escapeHtml(s.shift_ppm.toFixed(1))} ppm</td>
      <td class="v"><strong>${escapeHtml(s.carbon_type)}</strong> ×${escapeHtml(s.count)} · <small>${phaseLabel(s.dept135_phase)}</small></td>
      <td class="k">${escapeHtml(s.group_name)}<br><small>${escapeHtml(s.range_ppm[0])}–${escapeHtml(s.range_ppm[1])} ppm</small></td>
    </tr>`
  ).join("");
  return `<div class="groups">${badge(c13.confidence)}
      <span class="pill info">${escapeHtml(c13.n_signals)} signal(aux) · ${escapeHtml(c13.total_carbons)}C</span>
      <span class="pill">CH₃:${dc.CH3 || 0} · CH₂:${dc.CH2 || 0} · CH:${dc.CH || 0} · C:${dc.C || 0}</span></div>
    ${c13SpectrumSvg(c13)}
    <table><thead><tr><th>δ ¹³C (ppm)</th><th>Type / DEPT-135</th><th>Environnement</th></tr></thead>
      <tbody>${rows}</tbody></table>
    <div class="src">${escapeHtml(c13.disclaimer || "")}</div>
    <div class="src">${escapeHtml(c13.source || "")}</div>`;
}

/** Build the complete 4-tab Spectroscopy Workbench card for /api/spectro output. */
export function irResultCard(data) {
  const ir = data.ir || data;
  const nmr = data.hnmr || null;
  const c13 = data.c13nmr || null;
  const ms = data.ms || null;
  const irCount = ir?.n_bands || 0;
  const nmrCount = nmr?.n_signals || 0;
  const c13Count = c13?.n_signals || 0;
  const msMass = ms ? ms.monoisotopic_mass.toFixed(2) : "—";

  return `<div class="card spectro-workbench">
    <h3>Spectroscopie analytique ${learnButton("spectro")}</h3>
    ${molecule(data.drawing, data.smiles)}
    <div class="spectro-tabs" role="tablist">
      <button type="button" class="spectro-tab active" data-tab="ir" role="tab" aria-selected="true">IR (${escapeHtml(irCount)})</button>
      <button type="button" class="spectro-tab" data-tab="hnmr" role="tab" aria-selected="false">¹H RMN (${escapeHtml(nmrCount)})</button>
      <button type="button" class="spectro-tab" data-tab="c13" role="tab" aria-selected="false">¹³C / DEPT (${escapeHtml(c13Count)})</button>
      <button type="button" class="spectro-tab" data-tab="ms" role="tab" aria-selected="false">MS (M=${escapeHtml(msMass)})</button>
    </div>
    <div class="spectro-pane" data-pane="ir">${irTabBody(ir)}</div>
    <div class="spectro-pane hidden" data-pane="hnmr">${nmrTabBody(nmr)}</div>
    <div class="spectro-pane hidden" data-pane="c13">${c13TabBody(c13)}</div>
    <div class="spectro-pane hidden" data-pane="ms">${msTabBody(ms)}</div>
  </div>`;
}

function nearestCurveY(points, xVal) {
  if (!points?.length) return 0;
  let best = points[0], bestD = Math.abs(points[0][0] - xVal);
  for (let i = 1; i < points.length; i++) {
    const d = Math.abs(points[i][0] - xVal);
    if (d < bestD) { bestD = d; best = points[i]; }
  }
  return best[1];
}

function wireOscilloscope(wb, kind, cfg) {
  const svg = wb.querySelector(`[data-spec-svg="${kind}"]`);
  const readout = wb.querySelector(`[data-readout="${kind}"]`);
  if (!svg || !readout) return;

  const crossX = svg.querySelector(".crosshair-x");
  const dot = svg.querySelector(".crosshair-dot");
  const rows = Array.from(wb.querySelectorAll(`tr[data-peak-kind="${kind}"]`));

  function setHotRow(activeRow) {
    rows.forEach((r) => r.classList.toggle("peak-hot", r === activeRow));
  }

  function lockAt(xVal, yVal, text, hotRow = null) {
    const px = cfg.xOf(xVal).toFixed(1);
    const py = cfg.yOf(yVal).toFixed(1);
    crossX.setAttribute("x1", px);
    crossX.setAttribute("x2", px);
    dot.setAttribute("cx", px);
    dot.setAttribute("cy", py);
    crossX.classList.remove("hidden");
    dot.classList.remove("hidden");
    readout.textContent = text;
    setHotRow(hotRow);
  }

  svg.addEventListener("mousemove", (ev) => {
    const rect = svg.getBoundingClientRect();
    const svgX = ((ev.clientX - rect.left) / rect.width) * 540;
    const clampedX = Math.max(cfg.padL, Math.min(540 - cfg.padR, svgX));
    const domainX = cfg.valOfX(clampedX);
    const snap = cfg.onMove(domainX, rows);
    if (snap) lockAt(snap.x, snap.y, snap.text, snap.row);
  });

  svg.addEventListener("mouseleave", () => {
    crossX.classList.add("hidden");
    dot.classList.add("hidden");
    setHotRow(null);
  });

  rows.forEach((row) => {
    row.addEventListener("mouseenter", () => {
      const snap = cfg.onRow(row);
      if (snap) lockAt(snap.x, snap.y, snap.text, row);
    });
    row.addEventListener("mouseleave", () => {
      crossX.classList.add("hidden");
      dot.classList.add("hidden");
      setHotRow(null);
    });
  });
}

/** Attach interactive tab switching AND live oscilloscope crosshairs to a spectroscopy workbench. */
export function bindSpectroTabs(root, data) {
  const wb = root?.querySelector(".spectro-workbench");
  if (!wb) return;
  const tabs = wb.querySelectorAll(".spectro-tab");
  const panes = wb.querySelectorAll(".spectro-pane");
  tabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      tabs.forEach((t) => {
        const on = t.dataset.tab === target;
        t.classList.toggle("active", on);
        t.setAttribute("aria-selected", on ? "true" : "false");
      });
      panes.forEach((p) => p.classList.toggle("hidden", p.dataset.pane !== target));
    });
  });

  if (!data) return;
  const ir = data.ir || data;
  const nmr = data.hnmr;
  const c13 = data.c13nmr;
  const ms = data.ms;

  // 1. IR Oscilloscope (4000 -> 400 cm^-1)
  if (ir?.spectrum?.length) {
    const padL = 44, padR = 16, padT = 18, padB = 34, W = 540, H = 220;
    const xOf = (nu) => padL + ((4000 - nu) / 3600) * (W - padL - padR);
    const yOf = (t) => padT + ((100 - t) / 100) * (H - padT - padB);
    const valOfX = (px) => 4000 - ((px - padL) / (W - padL - padR)) * 3600;
    wireOscilloscope(wb, "ir", {
      padL, padR, xOf, yOf, valOfX,
      onMove: (nu, rows) => {
        const t = nearestCurveY(ir.spectrum, nu);
        let bestIdx = -1, bestD = 90;
        (ir.bands || []).forEach((b, i) => {
          const d = Math.abs(b.peak_cm1 - nu);
          if (d < bestD) { bestD = d; bestIdx = i; }
        });
        const band = bestIdx >= 0 ? ir.bands[bestIdx] : null;
        return {
          x: nu, y: t,
          text: `ν̃ = ${Math.round(nu)} cm⁻¹  |  %T = ${t.toFixed(1)}%${band ? `  ·  ${band.group_name}` : ""}`,
          row: bestIdx >= 0 ? rows[bestIdx] : null,
        };
      },
      onRow: (row) => {
        const idx = Number(row.dataset.peakIdx);
        const b = ir.bands?.[idx];
        if (!b) return null;
        const t = nearestCurveY(ir.spectrum, b.peak_cm1);
        return { x: b.peak_cm1, y: t, text: `ν̃ = ${b.peak_cm1} cm⁻¹  |  %T = ${t.toFixed(1)}%  ·  ${b.group_name} (${b.mode})` };
      },
    });
  }

  // 2. 1H NMR Oscilloscope (12 -> 0 ppm)
  if (nmr?.spectrum?.length) {
    const padL = 38, padR = 16, padT = 22, padB = 34, W = 540, H = 220;
    const xOf = (ppm) => padL + ((12 - ppm) / 12) * (W - padL - padR);
    const yOf = (v) => padT + ((105 - v) / 105) * (H - padT - padB);
    const valOfX = (px) => 12 - ((px - padL) / (W - padL - padR)) * 12;
    wireOscilloscope(wb, "hnmr", {
      padL, padR, xOf, yOf, valOfX,
      onMove: (ppm, rows) => {
        const v = nearestCurveY(nmr.spectrum, ppm);
        let bestIdx = -1, bestD = 0.45;
        (nmr.signals || []).forEach((s, i) => {
          const d = Math.abs(s.shift_ppm - ppm);
          if (d < bestD) { bestD = d; bestIdx = i; }
        });
        const sig = bestIdx >= 0 ? nmr.signals[bestIdx] : null;
        return {
          x: ppm, y: v,
          text: `δ = ${ppm.toFixed(2)} ppm${sig ? `  |  ${sig.integration}H (${sig.multiplicity})  ·  ${sig.group_name}` : ""}`,
          row: bestIdx >= 0 ? rows[bestIdx] : null,
        };
      },
      onRow: (row) => {
        const idx = Number(row.dataset.peakIdx);
        const s = nmr.signals?.[idx];
        if (!s) return null;
        const v = nearestCurveY(nmr.spectrum, s.shift_ppm);
        return { x: s.shift_ppm, y: v, text: `δ = ${s.shift_ppm.toFixed(2)} ppm  |  ${s.integration}H (${s.multiplicity})  ·  ${s.group_name}` };
      },
    });
  }

  // 3. MS Stick Oscilloscope (0 -> maxMz)
  if (ms?.sticks?.length) {
    const svg = wb.querySelector('[data-spec-svg="ms"]');
    const maxMz = Number(svg?.dataset.maxMz || 200);
    const padL = 44, padR = 18, padT = 22, padB = 34, W = 540, H = 220;
    const xOf = (mz) => padL + (mz / maxMz) * (W - padL - padR);
    const yOf = (pct) => padT + ((105 - pct) / 105) * (H - padT - padB);
    const valOfX = (px) => ((px - padL) / (W - padL - padR)) * maxMz;
    wireOscilloscope(wb, "ms", {
      padL, padR, xOf, yOf, valOfX,
      onMove: (mz, rows) => {
        let best = ms.sticks[0], bestD = Infinity;
        ms.sticks.forEach((s) => {
          const d = Math.abs(s.mz - mz);
          if (d < bestD) { bestD = d; best = s; }
        });
        const matchRow = rows.find((r) => Math.abs(Number(r.dataset.peakX) - best.mz) < 0.6) || null;
        return {
          x: best.mz, y: best.intensity_pct,
          text: `m/z = ${best.mz}  |  ${best.intensity_pct}%  ·  ${best.label}`,
          row: matchRow,
        };
      },
      onRow: (row) => {
        const mz = Number(row.dataset.peakX);
        const pct = Number(row.dataset.peakY);
        return { x: mz, y: pct, text: `m/z = ${mz}  |  ${pct}%  ·  ${row.dataset.peakLabel || ""}` };
      },
    });
  }

  // 4. 13C NMR / DEPT-135 Oscilloscope + Mode Toggle (220 -> 0 ppm)
  if (c13?.signals?.length) {
    const padL = 38, padR = 16, W = 540;
    const xOf = (ppm) => padL + ((220 - ppm) / 220) * (W - padL - padR);
    const valOfX = (px) => 220 - ((px - padL) / (W - padL - padR)) * 220;
    let deptMode = false;
    const sticks = wb.querySelectorAll(".c13-stick");
    const modeBtns = wb.querySelectorAll("[data-c13-mode]");
    modeBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        deptMode = btn.dataset.c13Mode === "dept135";
        modeBtns.forEach((b) => b.classList.toggle("accent", b === btn));
        sticks.forEach((st) => {
          const phase = Number(st.dataset.phase);
          if (!deptMode) {
            st.classList.remove("hidden", "c13-neg");
            st.setAttribute("y2", st.dataset.yup);
          } else if (phase === 0) {
            st.classList.add("hidden");
          } else if (phase === -1) {
            st.classList.remove("hidden");
            st.classList.add("c13-neg");
            st.setAttribute("y2", st.dataset.ydown);
          } else {
            st.classList.remove("hidden", "c13-neg");
            st.setAttribute("y2", st.dataset.yup);
          }
        });
      });
    });
    wireOscilloscope(wb, "c13", {
      padL, padR, xOf, yOf: (y) => y, valOfX,
      onMove: (ppm, rows) => {
        let bestIdx = 0, bestD = Infinity;
        c13.signals.forEach((s, i) => {
          const d = Math.abs(s.shift_ppm - ppm);
          if (d < bestD) { bestD = d; bestIdx = i; }
        });
        const s = c13.signals[bestIdx];
        const y = deptMode && s.dept135_phase === -1 ? 168 : 66;
        return {
          x: s.shift_ppm, y,
          text: `δ = ${s.shift_ppm.toFixed(1)} ppm  |  ${s.carbon_type} ×${s.count}  ·  ${s.group_name}`,
          row: rows[bestIdx] || null,
        };
      },
      onRow: (row) => {
        const idx = Number(row.dataset.peakIdx);
        const s = c13.signals[idx];
        if (!s) return null;
        const y = deptMode && s.dept135_phase === -1 ? 168 : 66;
        return { x: s.shift_ppm, y, text: `δ = ${s.shift_ppm.toFixed(1)} ppm  |  ${s.carbon_type} ×${s.count}  ·  ${s.group_name}` };
      },
    });
  }
}
