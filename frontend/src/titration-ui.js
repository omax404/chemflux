/** Tactile Virtual Burette & Live-Color Erlenmeyer Titration Console (v1.1.0). */
import { escapeHtml, badge } from "./panels.js";
import { lineChart } from "./charts.js";

function hexToRgb(hex) {
  const h = (hex || "#888888").replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** Smooth Henderson-Hasselbalch indicator color blend across [low, high]. */
function indicatorColorAtPh(ind, ph) {
  if (!ind) return "#c7d8e8";
  const mid = 0.5 * (ind.low + ind.high);
  const span = Math.max(0.4, (ind.high - ind.low) / 2);
  // Logistic fraction of base form [In-]/([HIn]+[In-])
  const frac = 1 / (1 + Math.pow(10, (mid - ph) / (span * 0.7)));
  const a = hexToRgb(ind.acid_color);
  const b = hexToRgb(ind.base_color);
  const r = Math.round(a[0] + (b[0] - a[0]) * frac);
  const g = Math.round(a[1] + (b[1] - a[1]) * frac);
  const bl = Math.round(a[2] + (b[2] - a[2]) * frac);
  return `rgb(${r}, ${g}, ${bl})`;
}

/** Linear interpolation of exact charge-balance curve pH(V). */
function interpPh(curve, vol) {
  if (!curve || !curve.length) return 7.0;
  if (vol <= curve[0][0]) return curve[0][1];
  const last = curve[curve.length - 1];
  if (vol >= last[0]) return last[1];
  let lo = 0, hi = curve.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (curve[mid][0] <= vol) lo = mid;
    else hi = mid;
  }
  const [v0, p0] = curve[lo];
  const [v1, p1] = curve[hi];
  const t = v1 > v0 ? (vol - v0) / (v1 - v0) : 0;
  return p0 + (p1 - p0) * t;
}

/** Build the complete HTML for the tactile titration console + curves + indicator table. */
export function titrationConsoleHtml(data) {
  const eqPts = data.equivalence_points || [];
  const halfPts = data.half_equivalence_points || [];
  const allInds = data.all_indicators || [];
  const defaultInd = eqPts[0]?.indicators?.[0] || allInds[0] || null;
  const maxVol = data.curve?.length ? data.curve[data.curve.length - 1][0] : 50;
  const firstEq = eqPts[0];

  const eqRows = eqPts.map((pt) => {
    const inds = (pt.indicators || []).map((ind) =>
      `<span class="ind-swatch" style="background:linear-gradient(90deg, ${escapeHtml(ind.acid_color)} 0%, ${escapeHtml(ind.base_color)} 100%)"></span>` +
      `<span>${escapeHtml(ind.indicator)} (${escapeHtml(ind.low)}–${escapeHtml(ind.high)})</span>`
    ).join("<br>") || "<small>Aucun indicateur du catalogue dans cette zone</small>";
    return `<tr>
      <td class="k">Équivalence #${escapeHtml(pt.index)}</td>
      <td class="v">${escapeHtml(pt.volume_mL)} mL</td>
      <td class="v"><strong>pH ${escapeHtml(pt.ph)}</strong></td>
      <td class="k">${inds}</td>
    </tr>`;
  }).join("");

  const halfHtml = halfPts.length
    ? `<div class="groups">${halfPts.map((h) =>
        `<span class="pill">½-éq #${escapeHtml(h.index)} : ${escapeHtml(h.volume_mL)} mL → pH ${escapeHtml(h.ph)} (pKa ${escapeHtml(h.pka)})</span>`
      ).join("")}</div>`
    : "";

  const indOptions = allInds.map((ind) =>
    `<option value="${escapeHtml(ind.indicator)}"${defaultInd && ind.indicator === defaultInd.indicator ? " selected" : ""}>${escapeHtml(ind.indicator)} (${ind.low}–${ind.high})</option>`
  ).join("");

  const titrantLabel = data.analyte_type === "base" ? "HCl" : "NaOH";
  const phChart = lineChart({
    title: `Courbe de titrage pH(V) — ${data.acid_type}`,
    xLabel: `Volume de ${titrantLabel} versé V (mL)`,
    yLabel: "pH",
    yDomain: [0, 14],
    series: [{ label: "pH(V)", points: data.curve, line: true, dots: false }],
    vline: firstEq ? { x: firstEq.volume_mL, label: `Veq ${firstEq.volume_mL} mL` } : null,
    note: `pH initial = ${data.initial_ph} · ${data.method}`,
  });

  const derivChart = data.derivative_curve?.length
    ? lineChart({
        title: "Courbe dérivée première |dpH/dV|",
        xLabel: `Volume de ${titrantLabel} versé V (mL)`,
        yLabel: "|dpH / dV|",
        series: [{ label: "|dpH/dV|", points: data.derivative_curve, line: true, dots: false }],
        vline: firstEq ? { x: firstEq.volume_mL, label: "Pic Veq" } : null,
      })
    : "";

  const initColor = indicatorColorAtPh(defaultInd, data.initial_ph);

  return `<div class="titration-workbench">
    <div class="groups">${badge(data.confidence)}
      <span class="pill info">${escapeHtml(data.acid_type)}</span>
      <span class="pill">pH₀ = ${escapeHtml(data.initial_ph)}</span></div>

    <div class="burette-console">
      <div class="burette-rig">
        <svg viewBox="0 0 110 154" class="burette-svg" role="img" aria-label="Burette et Erlenmeyer en temps réel">
          <!-- Burette tube -->
          <rect x="48" y="4" width="14" height="62" rx="2" fill="none" stroke="currentColor" stroke-opacity="0.45" stroke-width="1.4"/>
          <rect class="burette-liq" x="49.2" y="10" width="11.6" height="54.8" fill="var(--accent)" fill-opacity="0.28"/>
          <line x1="48" y1="20" x2="53" y2="20" stroke="currentColor" stroke-opacity="0.4" stroke-width="1"/>
          <line x1="48" y1="35" x2="53" y2="35" stroke="currentColor" stroke-opacity="0.4" stroke-width="1"/>
          <line x1="48" y1="50" x2="53" y2="50" stroke="currentColor" stroke-opacity="0.4" stroke-width="1"/>
          <!-- Stopcock & tip -->
          <line x1="42" y1="68" x2="68" y2="68" stroke="currentColor" stroke-opacity="0.65" stroke-width="2.4" stroke-linecap="round"/>
          <path d="M52 66 L55 78 L58 66 Z" fill="none" stroke="currentColor" stroke-opacity="0.45" stroke-width="1.2"/>
          <circle class="burette-drop" cx="55" cy="84" r="2.2" fill="var(--accent)" opacity="0"/>
          <!-- Erlenmeyer flask -->
          <path class="flask-liq" d="M37 112 L73 112 L88 144 Q90 148 84 148 L26 148 Q20 148 22 144 Z" fill="${initColor}" fill-opacity="0.82"/>
          <path d="M46 88 L46 102 L22 144 Q19 149 26 149 L84 149 Q91 149 88 144 L64 102 L64 88" fill="none" stroke="currentColor" stroke-opacity="0.6" stroke-width="1.6" stroke-linejoin="round"/>
          <line x1="43" y1="88" x2="67" y2="88" stroke="currentColor" stroke-opacity="0.6" stroke-width="1.8" stroke-linecap="round"/>
        </svg>
      </div>

      <div class="burette-controls">
        <div class="ph-display">
          <div>
            <div class="k">pH-mètre en direct</div>
            <div class="ph-val" data-role="ph-val">${escapeHtml(Number(data.initial_ph).toFixed(2))}</div>
          </div>
          <div>
            <div class="k">Volume ${escapeHtml(titrantLabel)}</div>
            <div class="vol-val" data-role="vol-val">0.00 mL</div>
          </div>
          <span class="virage-badge hidden" data-role="virage">VIRAGE</span>
        </div>

        <input type="range" class="stopcock-slider" data-role="slider" min="0" max="${escapeHtml(maxVol)}" step="0.05" value="0" aria-label="Volume de titrant versé"/>

        <div class="stopcock-bar">
          <button type="button" class="micro-btn" data-step="-1">−1 mL</button>
          <button type="button" class="micro-btn" data-step="-0.05">−1 goutte</button>
          <button type="button" class="micro-btn" data-step="0.05">+1 goutte</button>
          <button type="button" class="micro-btn" data-step="1">+1 mL</button>
          ${firstEq ? `<button type="button" class="micro-btn accent" data-jump="${escapeHtml(firstEq.volume_mL)}">→ Veq (${escapeHtml(firstEq.volume_mL)})</button>` : ""}
        </div>

        <label class="ind-picker">
          <span>Indicateur coloré</span>
          <select data-role="ind-select">${indOptions}</select>
        </label>
      </div>
    </div>

    ${halfHtml}
    <div class="titration-ph-plot">${phChart}</div>
    ${derivChart}
    <table><thead><tr><th>Point</th><th>Volume</th><th>pH</th><th>Indicateur(s) conseillé(s)</th></tr></thead>
      <tbody>${eqRows}</tbody></table>
    <div class="src">${escapeHtml(data.source || "")}</div>
  </div>`;
}

/** Attach live burette, flask color, pH meter, and SVG curve cursor bindings. */
export function bindTitrationConsole(root, data) {
  const wb = root?.querySelector(".titration-workbench");
  if (!wb || !data?.curve?.length) return;

  const slider = wb.querySelector('[data-role="slider"]');
  const phEl = wb.querySelector('[data-role="ph-val"]');
  const volEl = wb.querySelector('[data-role="vol-val"]');
  const virageEl = wb.querySelector('[data-role="virage"]');
  const indSelect = wb.querySelector('[data-role="ind-select"]');
  const flaskLiq = wb.querySelector(".flask-liq");
  const buretteLiq = wb.querySelector(".burette-liq");
  const drop = wb.querySelector(".burette-drop");

  // Inject live cursor into the pH(V) SVG chart (same 400x228 coordinate system as charts.js)
  const phSvg = wb.querySelector(".titration-ph-plot svg.chart");
  let cursorLine = null, cursorDot = null;
  const maxVol = data.curve[data.curve.length - 1][0] || 50;
  const xOf = (v) => 56 + (v / maxVol) * 328;
  const yOf = (p) => 190 - (p / 14) * 174;

  if (phSvg) {
    const ns = "http://www.w3.org/2000/svg";
    cursorLine = document.createElementNS(ns, "line");
    cursorLine.setAttribute("class", "crosshair-x");
    cursorLine.setAttribute("y1", "16");
    cursorLine.setAttribute("y2", "190");
    cursorDot = document.createElementNS(ns, "circle");
    cursorDot.setAttribute("class", "crosshair-dot");
    cursorDot.setAttribute("r", "4.5");
    phSvg.appendChild(cursorLine);
    phSvg.appendChild(cursorDot);
  }

  const allInds = data.all_indicators || [];
  const eqPts = data.equivalence_points || [];
  let dropTimer = null;

  function renderAt(vol, flashDrop = false) {
    const v = Math.max(0, Math.min(maxVol, Number(vol) || 0));
    slider.value = v.toFixed(2);
    const ph = interpPh(data.curve, v);
    phEl.textContent = ph.toFixed(2);
    volEl.textContent = `${v.toFixed(2)} mL`;

    const activeInd = allInds.find((i) => i.indicator === indSelect?.value) || allInds[0];
    if (flaskLiq) flaskLiq.setAttribute("fill", indicatorColorAtPh(activeInd, ph));

    // Burette meniscus falls linearly with delivered volume
    if (buretteLiq) {
      const fracLeft = Math.max(0.06, 1 - v / maxVol);
      const h = 54.8 * fracLeft;
      buretteLiq.setAttribute("y", (64.8 - h).toFixed(1));
      buretteLiq.setAttribute("height", h.toFixed(1));
    }

    // Virage proximity indicator
    const nearEq = eqPts.some((pt) => Math.abs(v - pt.volume_mL) <= 0.25);
    if (virageEl) virageEl.classList.toggle("hidden", !nearEq);

    // Sync SVG curve cursor
    if (cursorLine && cursorDot) {
      const cx = xOf(v).toFixed(1);
      const cy = yOf(ph).toFixed(1);
      cursorLine.setAttribute("x1", cx);
      cursorLine.setAttribute("x2", cx);
      cursorDot.setAttribute("cx", cx);
      cursorDot.setAttribute("cy", cy);
    }

    if (flashDrop && drop) {
      drop.setAttribute("opacity", "1");
      clearTimeout(dropTimer);
      dropTimer = setTimeout(() => drop.setAttribute("opacity", "0"), 180);
    }
  }

  slider.addEventListener("input", () => renderAt(slider.value, true));
  indSelect?.addEventListener("change", () => renderAt(slider.value, false));
  wb.querySelectorAll("[data-step]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const next = Number(slider.value) + Number(btn.dataset.step);
      renderAt(next, true);
    });
  });
  wb.querySelectorAll("[data-jump]").forEach((btn) => {
    btn.addEventListener("click", () => renderAt(Number(btn.dataset.jump), true));
  });

  renderAt(0, false);
}
