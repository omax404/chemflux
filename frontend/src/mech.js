/** Mechanism viewer. Timeline t in [0, n-1]: within a step, arrows draw first
 *  (0 to 0.55), then atoms move while bonds break (red) and form (green). */
import data from "../../data/mechanisms.json";
import { build, changes, describeAtom } from "./mech-logic.js";

const $ = (id) => document.getElementById(id);
const SPLIT = 0.55, SECONDS_PER_STEP = 3.2;
let mech = data[0], frames = build(mech), t = 0, playing = false, last = 0;

const lerp = (a, b, k) => a + (b - a) * k;
const ease = (k) => k * k * (3 - 2 * k);

function positions(i, k) {
  const a = frames[i], b = frames[i + 1] || a;
  return Object.fromEntries(Object.keys(mech.atoms).map((id) =>
    [id, [lerp(a.pos[id][0], b.pos[id][0], k), lerp(a.pos[id][1], b.pos[id][1], k)]]));
}

function bondSvg(p, bond, cls, opacity = 1) {
  const [x1, y1] = p[bond.a], [x2, y2] = p[bond.b];
  const len = Math.hypot(x2 - x1, y2 - y1) || 1, nx = -(y2 - y1) / len, ny = (x2 - x1) / len;
  if (bond.stereo === "w") return `<path class="wedge ${cls}" opacity="${opacity}" d="M${x1} ${y1}L${x2 + nx * 6} ${y2 + ny * 6}L${x2 - nx * 6} ${y2 - ny * 6}z"/>`;
  const offsets = { 1: [0], 2: [-4, 4], 3: [-6, 0, 6] }[bond.order] || [0];
  return offsets.map((o, n) => `<line class="bond ${cls}${n ? " pi" : ""}${bond.stereo === "h" ? " hash" : ""}" opacity="${opacity}" x1="${x1 + nx * o}" y1="${y1 + ny * o}" x2="${x2 + nx * o}" y2="${y2 + ny * o}"><title>${bond.a} – ${bond.b} (ordre ${bond.order})</title></line>`).join("");
}

/** Directions around an atom that are farthest from its bonds. */
function freeAngles(p, frame, id, count) {
  const used = Object.values(frame.bonds).filter((b) => b.a === id || b.b === id)
    .map((b) => { const o = p[b.a === id ? b.b : b.a]; return Math.atan2(o[1] - p[id][1], o[0] - p[id][0]); });
  const out = [];
  for (let n = 0; n < count; n++) {
    let best = 0, score = -1;
    for (let a = -Math.PI; a < Math.PI; a += Math.PI / 12) {
      const gap = Math.min(7, ...[...used, ...out].map((u) => Math.abs(Math.atan2(Math.sin(a - u), Math.cos(a - u)))));
      if (gap > score) { best = a; score = gap; }
    }
    out.push(best);
  }
  return out;
}

function atomSvg(p, frame, id) {
  const [el, , , text] = mech.atoms[id], [x, y] = p[id];
  const label = text || el, wide = label.length > 2;
  const showDots = !["H", "R", "Mn", "Cr", "Zn", "Ni"].includes(el);
  const nb = showDots ? frame.nb[id] : 0;
  const angles = freeAngles(p, frame, id, Math.ceil(nb / 2));
  const dots = angles.map((a, n) => {
    const cx = x + Math.cos(a) * 23, cy = y + Math.sin(a) * 23;
    if (nb % 2 && n === angles.length - 1) return `<circle class="radical" cx="${cx}" cy="${cy}" r="3.6"/>`;
    return [-4, 4].map((d) => `<circle class="electron" cx="${cx - Math.sin(a) * d}" cy="${cy + Math.cos(a) * d}" r="2.6"/>`).join("");
  }).join("");
  const q = frame.q[id], badge = el === "R" ? "" : q ? `${Math.abs(q) > 1 ? Math.abs(q) : ""}${q > 0 ? "+" : "−"}` : "";
  const lobe = frame.lobe === id ? `<ellipse class="lobe" cx="${x}" cy="${y - 33}" rx="13" ry="25"/><ellipse class="lobe" cx="${x}" cy="${y + 33}" rx="13" ry="25"/>` : "";
  return `${lobe}<g class="atom el-${el}" data-atom="${id}" tabindex="0"><rect x="${x - (wide ? 20 : 14)}" y="${y - 14}" width="${wide ? 40 : 28}" height="28" rx="14"/><text x="${x}" y="${y + 5}">${label}</text></g>${dots}` +
    (badge ? `<g class="charge"><circle cx="${x + 18}" cy="${y - 18}" r="9"/><text x="${x + 18}" y="${y - 14}">${badge}</text></g>` : "") +
    (frame.partial?.[id] ? `<text class="partial" x="${x}" y="${y - 36}">${frame.partial[id]}</text>` : "");
}

/** Cubic Bezier from an electron source to its sink. */
function arrowSvg(p, frame, [from, to, fish], progress) {
  const point = (ref) => {
    const [kind, id] = ref.split(":");
    if (kind === "b") { const [a, b] = id.split("-"); return [(p[a][0] + p[b][0]) / 2, (p[a][1] + p[b][1]) / 2]; }
    if (kind === "a") return p[id];
    const [angle] = freeAngles(p, frame, id, 1);
    return [p[id][0] + Math.cos(angle) * 24, p[id][1] + Math.sin(angle) * 24];
  };
  const [x1, y1] = point(from), end = point(to);
  const len = Math.hypot(end[0] - x1, end[1] - y1) || 1, nx = -(end[1] - y1) / len, ny = (end[0] - x1) / len;
  const trim = to.startsWith("a:") ? 17 : 4;
  const x2 = end[0] - ((end[0] - x1) / len) * trim + nx * 5, y2 = end[1] - ((end[1] - y1) / len) * trim + ny * 5;
  const bow = Math.max(34, len * 0.45);
  const c = [x1 + (x2 - x1) * 0.2 + nx * bow, y1 + (y2 - y1) * 0.2 + ny * bow, x1 + (x2 - x1) * 0.8 + nx * bow, y1 + (y2 - y1) * 0.8 + ny * bow];
  const at = (k, i) => { const s = [x1, y1][i], e = [x2, y2][i]; return (1 - k) ** 3 * s + 3 * (1 - k) ** 2 * k * c[i] + 3 * (1 - k) * k * k * c[i + 2] + k ** 3 * e; };
  const head = progress >= 0.98 ? `marker-end="url(#${fish ? "mh-fish" : "mh-full"})"` : "";
  return `<path class="curly" pathLength="1" stroke-dasharray="${progress} 1" d="M${x1} ${y1}C${c[0]} ${c[1]} ${c[2]} ${c[3]} ${x2} ${y2}" ${head}/>` +
    (progress < 0.98 ? `<circle class="moving" cx="${at(progress, 0)}" cy="${at(progress, 1)}" r="4"/>` : "");
}

function render() {
  const i = Math.min(Math.floor(t + 1e-6), frames.length - 1);
  const f = Math.max(0, t - i), frame = frames[i], next = frames[i + 1];
  const move = next && f > SPLIT ? ease((f - SPLIT) / (1 - SPLIT)) : 0;
  const p = positions(i, move);
  const diff = next ? changes(frame, next) : { broken: [], formed: [] };
  const changing = new Set([...diff.broken, ...diff.formed].map((b) => [b.a, b.b].sort().join("-")));
  const shown = (id) => !frame.hide.has(id);
  let bonds = Object.entries(frame.bonds).filter(([, b]) => shown(b.a) && shown(b.b))
    .map(([k, b]) => (move && changing.has(k) && !next.bonds[k]) ? bondSvg(p, b, "breaking", 1 - move) : bondSvg(p, b, "")).join("");
  if (move) {
    bonds += diff.formed.map((b) => bondSvg(p, { ...b, order: 1 }, "forming", move)).join("");
    bonds += diff.broken.map((b) => bondSvg(p, { ...b, order: 1, stereo: "" }, "breaking", (1 - move) * 0.9)).join("");
  }
  const progress = f === 0 ? 1 : Math.min(1, f / SPLIT);
  const arrows = move ? "" : frame.arrows.map((a) => arrowSvg(p, frame, a, progress)).join("");
  $("mech-svg").innerHTML = `<defs>
    <marker id="mh-full" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10L3 5z"/></marker>
    <marker id="mh-fish" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L3 5z"/></marker></defs>
    ${bonds}${Object.keys(mech.atoms).filter(shown).map((id) => atomSvg(p, frame, id)).join("")}${arrows}`;
  $("mech-slider").value = t;
  if (render.frame !== `${mech.id}:${i}`) { render.frame = `${mech.id}:${i}`; explain(i); }
}

function explain(i) {
  const frame = frames[i], next = frames[i + 1];
  const name = (id) => mech.atoms[id][3] || mech.atoms[id][0];
  const sign = (b) => b.kind === "π" ? "=" : "–";
  const list = (items) => items.length ? `<ul>${items.map((b) => `<li>${name(b.a)}${sign(b)}${name(b.b)} : liaison ${b.kind}</li>`).join("")}</ul>` : "<p>Aucune.</p>";
  const diff = next ? changes(frame, next) : null;
  $("mech-count").textContent = `Étape ${i + 1} / ${frames.length}`;
  $("mech-step-title").textContent = frame.title;
  $("mech-explain").innerHTML = `<p>${frame.explain}</p>
    <h3>Ce qui change</h3>${diff ? `<h4 class="broke">Liaisons rompues</h4>${list(diff.broken)}<h4 class="made">Liaisons formées</h4>${list(diff.formed)}` : "<p>État final.</p>"}
    <h3>Pourquoi</h3><p>${frame.why}</p><h3>Réflexe d'examen</h3><p class="reflex">${mech.reflex}</p>
    <p class="mech-src">Source : ${mech.source}. Schéma qualitatif : géométrie et vitesses non à l'échelle.</p>`;
}

function setPlaying(on) {
  playing = on;
  $("mech-play").textContent = on ? "Pause" : "Lecture";
  if (on) { if (t >= frames.length - 1) t = 0; last = performance.now(); requestAnimationFrame(tick); }
}
function tick(now) {
  if (!playing) return;
  t = Math.min(frames.length - 1, t + Math.max(0, now - last) / 1000 / SECONDS_PER_STEP);
  last = now;
  render();
  if (t >= frames.length - 1) setPlaying(false); else requestAnimationFrame(tick);
}
function go(value) { setPlaying(false); t = Math.min(frames.length - 1, Math.max(0, value)); render(); }

function choose(id) {
  mech = data.find((m) => m.id === id) || mech;
  frames = build(mech);
  $("mech-slider").max = frames.length - 1;
  $("mech-info").textContent = "Survolez un atome.";
  $("mech-equation").textContent = mech.equation;
  go(0);
  list();
}
function list() {
  const family = $("mech-family").value;
  const query = $("mech-search").value.trim().toLowerCase();
  const found = data.filter((m) => (!family || m.family === family) && `${m.title} ${m.family} ${m.reflex}`.toLowerCase().includes(query));
  $("mech-list").innerHTML = found.map((m) => `<button type="button" data-mech="${m.id}" aria-pressed="${m === mech}"><small>${m.family}</small>${m.title}</button>`).join("") || "<p>Aucune réaction.</p>";
}

function inspect(ev) {
  const el = ev.target.closest("[data-atom]");
  if (!el) return;
  const info = describeAtom(mech, frames[Math.min(Math.floor(t + 1e-6), frames.length - 1)], el.dataset.atom);
  $("mech-info").textContent = info.element === "R" ? "Groupe carboné (non détaillé)." :
    `${info.element} · charge formelle ${info.charge > 0 ? "+" : ""}${info.charge}` +
    (info.oxidation === null || mech.states.some((s) => s.set) ? "" : ` · degré d'oxydation ${info.oxidation > 0 ? "+" : ""}${info.oxidation}`) +
    ` · hybridation ${info.hybridisation}`;
}

export function showMech(visible) {
  $("mech").classList.toggle("hidden", !visible);
  document.querySelector("main").classList.toggle("mech-open", visible);
  if (!visible) setPlaying(false);
  else document.querySelectorAll("#sidebar button").forEach((b) => b.classList.toggle("active", b.id === "btn-mech"));
}

export function initMech() {
  $("mech-family").innerHTML = '<option value="">Toutes les familles</option>' + [...new Set(data.map((m) => m.family))].map((f) => `<option>${f}</option>`).join("");
  $("mech-family").addEventListener("change", list);
  $("mech-search").addEventListener("input", list);
  $("mech-list").addEventListener("click", (ev) => { const b = ev.target.closest("[data-mech]"); if (b) choose(b.dataset.mech); });
  $("mech-play").addEventListener("click", () => setPlaying(!playing));
  $("mech-prev").addEventListener("click", () => go(Math.ceil(t - 1e-6) - 1));
  $("mech-next").addEventListener("click", () => go(Math.floor(t + 1e-6) + 1));
  $("mech-slider").addEventListener("input", (ev) => go(Number(ev.target.value)));
  $("mech-svg").addEventListener("pointerover", inspect);
  $("mech-svg").addEventListener("focusin", inspect);
  $("sidebar").addEventListener("click", (ev) => { const b = ev.target.closest("button"); if (b) showMech(b.id === "btn-mech"); });
  choose(mech.id);
  const link = new URLSearchParams(location.hash.slice(1));
  if (link.get("tool") === "mech") {
    if (link.get("id")) choose(link.get("id"));
    showMech(true);
    go(Number(link.get("t")) || 0);
  }
}
