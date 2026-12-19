/** Interactive Step-by-Step Dynamic Mechanism Explorer + ΔG‡ Reaction Coordinate UI (v3.0.0). */
import { escapeHtml, badge } from "./panels.js";
import { molecule } from "./results.js";

export const REAGENT_PRESETS = [
  { label: "HO⁻ (NaOH)", smiles: "[OH-]" },
  { label: "t-BuO⁻ (E2)", smiles: "[O-]C(C)(C)C" },
  { label: "CN⁻ (NaCN)", smiles: "[C-]#N" },
  { label: "NH₃", smiles: "N" },
  { label: "CH₃NH₂", smiles: "CN" },
  { label: "EtOH", smiles: "CCO" },
  { label: "H₂O", smiles: "O" },
  { label: "HBr", smiles: "Br" },
  { label: "CH₃MgBr", smiles: "C[Mg]Br" },
  { label: "NaBH₄", smiles: "[BH4-]" },
  { label: "NO₂⁺ (SEAr)", smiles: "O=[N+]=O" },
  { label: "Br₂ (SEAr)", smiles: "BrBr" },
];

function speciesRow(list) {
  return list.map((sp) => `<div class="mg-sp">${molecule(sp.drawing, sp.smiles)}</div>`).join('<span class="mg-plus">+</span>');
}

function sitePills(sites, prefix) {
  if (!sites?.length) return "";
  const cls = (r) => (r === "electrophile" || r === "leaving_group" ? "warn" : r === "nucleophile" ? "info" : "good");
  return `<div class="groups"><span class="k">${escapeHtml(prefix)} :</span>${sites.map((s) =>
    `<span class="pill ${cls(s.role)}">${escapeHtml(s.label)}</span>`
  ).join("")}</div>`;
}

function reactionCoordinateSvg(profile) {
  if (!profile || profile.length < 3) return "";
  const W = 520, H = 148, padL = 36, padR = 20, padT = 22, padB = 26;
  const gVals = profile.map((p) => p.rel_g_kcal);
  const gMin = Math.min(...gVals) - 4;
  const gMax = Math.max(...gVals) + 4;
  const xStep = (W - padL - padR) / (profile.length - 1);
  const pts = profile.map((p, i) => ({
    ...p,
    x: padL + i * xStep,
    y: padT + ((gMax - p.rel_g_kcal) / (gMax - gMin)) * (H - padT - padB),
  }));

  // Smooth horizontal-tangent cubic Bezier curve through each critical point (reactants, TS, Int, products)
  let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i], b = pts[i + 1];
    const mx = ((a.x + b.x) / 2).toFixed(1);
    d += ` C ${mx} ${a.y.toFixed(1)}, ${mx} ${b.y.toFixed(1)}, ${b.x.toFixed(1)} ${b.y.toFixed(1)}`;
  }

  const zeroY = padT + ((gMax - 0) / (gMax - gMin)) * (H - padT - padB);
  const nodesHtml = pts.map((p, idx) => {
    const cls = p.is_rds ? "rc-node rds" : p.type === "ts" ? "rc-node ts" : "rc-node";
    const dy = p.type === "ts" ? -9 : 14;
    return `<g class="${cls}" data-rc-idx="${idx}" data-rc-step="${p.step_index}" tabindex="0">
      <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${p.is_rds ? 5.2 : 4}" />
      <text x="${p.x.toFixed(1)}" y="${(p.y + dy).toFixed(1)}" text-anchor="middle">${escapeHtml(p.label)}</text>
    </g>`;
  }).join("");

  return `<div class="rc-box">
    <div class="inst-readout" data-rc-readout>Profil énergétique ΔG‡ (cliquer un TS ou intermédiaire pour inspecter l'étape)</div>
    <svg class="rc-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Profil énergétique ΔG">
      <line class="rc-axis" x1="${padL}" y1="${padT - 6}" x2="${padL}" y2="${H - padB}" />
      <line class="rc-axis" x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" />
      <line class="rc-zero" x1="${padL}" y1="${zeroY.toFixed(1)}" x2="${W - padR}" y2="${zeroY.toFixed(1)}" />
      <text class="rc-lbl" x="6" y="${padT + 4}">ΔG</text>
      <text class="rc-lbl" x="${W - padR}" y="${H - 6}" text-anchor="end">Coordonnée réactionnelle →</text>
      <path class="rc-curve" d="${d}" />
      ${nodesHtml}
    </svg>
  </div>`;
}

export function mechGenResultCard(data) {
  const sitesHtml = sitePills(data.substrate_sites, "Sites substrat") + sitePills(data.reagent_sites, "Sites réactif");

  if (!data.steps || !data.steps.length) {
    return `<div class="card"><h3>Générateur de mécanisme</h3>
      ${sitesHtml}
      <div class="src">${escapeHtml(data.prediction?.reason || "Aucune voie compatible.")}</div>
      ${data.prediction?.hint ? `<div class="src">${escapeHtml(data.prediction.hint)}</div>` : ""}</div>`;
  }

  const stepsHtml = data.steps.map((st, idx) => `
    <article class="mg-step" data-mg-step="${idx}">
      <div class="mg-step-head">
        <strong>Étape ${escapeHtml(st.step)}/${escapeHtml(data.n_steps)} · ${escapeHtml(st.title)}</strong>
        <div class="groups">
          <span class="pill info">${escapeHtml(st.elementary_type)}</span>
          ${st.is_rds ? '<span class="pill warn">Étape déterminante (RDS)</span>' : ""}
          <span class="pill ${st.charge_conserved ? "good" : "bad"}">Charge : ${st.charge_in} → ${st.charge_out}</span>
        </div>
      </div>
      <div class="inst-readout">Flèches courbes : ${st.curved_arrows.map((a) => escapeHtml(a)).join(" · ")}</div>
      <div class="mg-scheme">
        <div class="mg-side">${speciesRow(st.reactants)}</div>
        <div class="mg-arrow" aria-hidden="true">──►</div>
        <div class="mg-side">${speciesRow(st.products)}</div>
      </div>
      <p class="mg-note">${escapeHtml(st.explanation)}</p>
    </article>
  `).join("");

  return `<div class="card mg-workbench">
    <h3>${escapeHtml(data.mechanism_name)}</h3>
    <div class="groups">
      ${badge(data.confidence)}
      <span class="pill info">${escapeHtml(data.family)}</span>
      <span class="pill">${escapeHtml(data.n_steps)} étape(s) élémentaire(s)</span>
    </div>
    ${sitesHtml}
    ${reactionCoordinateSvg(data.energy_profile)}
    ${data.n_steps > 1 ? `<div class="stopcock-bar mg-nav">
      <button type="button" class="micro-btn" data-mg-act="prev">← Précédente</button>
      <button type="button" class="micro-btn accent" data-mg-act="next">Suivante →</button>
      <button type="button" class="micro-btn" data-mg-act="all">Tout afficher</button>
    </div>` : ""}
    <div class="mg-steps">${stepsHtml}</div>
    <div class="src">${escapeHtml(data.method || "")}</div>
    <div class="src">${escapeHtml(data.source || "")}</div>
  </div>`;
}

/** Bind interactive stepper navigation + clickable ΔG‡ reaction-coordinate nodes. */
export function bindMechGenStepper(root, nSteps, profile = []) {
  const wb = root?.querySelector(".mg-workbench");
  if (!wb) return;
  const steps = Array.from(wb.querySelectorAll(".mg-step"));
  const readout = wb.querySelector("[data-rc-readout]");
  let cur = 0;
  let showAll = true;

  function render() {
    steps.forEach((el, i) => el.classList.toggle("hidden", !showAll && i !== cur));
  }

  wb.querySelectorAll("[data-rc-idx]").forEach((node) => {
    const idx = Number(node.dataset.rcIdx);
    const pt = profile[idx];
    const activate = () => {
      if (pt && readout) {
        readout.textContent = `${pt.label} · ΔG ≈ ${pt.rel_g_kcal >= 0 ? "+" : ""}${pt.rel_g_kcal} kcal/mol${pt.hammond ? ` · ${pt.hammond}` : ""}`;
      }
      if (nSteps > 1 && pt) {
        showAll = false;
        cur = Math.max(0, Math.min(steps.length - 1, pt.step_index || 0));
        render();
      }
    };
    node.addEventListener("mouseenter", () => {
      if (pt && readout) {
        readout.textContent = `${pt.label} · ΔG ≈ ${pt.rel_g_kcal >= 0 ? "+" : ""}${pt.rel_g_kcal} kcal/mol${pt.hammond ? ` · ${pt.hammond}` : ""}`;
      }
    });
    node.addEventListener("click", activate);
  });

  if (nSteps > 1) {
    wb.querySelector('[data-mg-act="prev"]')?.addEventListener("click", () => {
      showAll = false;
      cur = (cur - 1 + steps.length) % steps.length;
      render();
    });
    wb.querySelector('[data-mg-act="next"]')?.addEventListener("click", () => {
      showAll = false;
      cur = (cur + 1) % steps.length;
      render();
    });
    wb.querySelector('[data-mg-act="all"]')?.addEventListener("click", () => {
      showAll = !showAll;
      render();
    });
    render();
  }
}
