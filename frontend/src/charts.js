/** Dependency-free SVG charts (offline) with 45° diagonal hatch & capsule bar styling. */
import { getLang } from "./i18n.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n) => (n === 0 ? "0" : Math.abs(n) >= 1e4 || Math.abs(n) < 1e-2
  ? n.toExponential(1) : String(Number(n.toPrecision(3))));
const isNum = (v) => v !== null && v !== "" && Number.isFinite(Number(v));

const SERIES_COLORS = ["var(--accent)", "var(--text)", "var(--muted)", "var(--good)", "var(--warn)", "var(--muted-soft)"];
let uid = 0;

function hatchPattern(id, stroke = "var(--accent)", opacity = "0.28") {
  return `<defs><pattern id="${id}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">` +
    `<line x1="0" y1="0" x2="0" y2="6" stroke="${stroke}" stroke-width="1.6" stroke-opacity="${opacity}"/></pattern></defs>`;
}

function ticks(lo, hi, count = 5) {
  const raw = (hi - lo) / count;
  const base = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * base).find((s) => s >= raw);
  const out = [];
  for (let i = Math.ceil(lo / step - 1e-9); i * step <= hi + step * 1e-9; i++) out.push(i * step);
  return out;
}

function range(values) {
  let lo = Math.min(...values), hi = Math.max(...values);
  if (lo === hi) { lo -= 1; hi += 1; }
  return [lo, hi];
}

const frame = (title, body, note) => {
  const expandLabel = getLang() === "en" ? "Expand" : "Agrandir";
  return `<figure class="figure">
  <figcaption><span>${esc(title)}</span><button type="button" class="enlarge-btn">${expandLabel}</button></figcaption>
  ${body}${note ? `<div class="src">${esc(note)}</div>` : ""}</figure>`;
};

/** series: [{points: [[x, y]], line: bool, dots: bool, dashed: bool, label?: string}] */
export function lineChart({ title, xLabel, yLabel, series, vline, note, yDomain }) {
  const clean = series.map((s) => ({ ...s, points: s.points
    .filter(([x, y]) => isNum(x) && isNum(y)).map(([x, y]) => [Number(x), Number(y)]) }));
  const all = clean.flatMap((s) => s.points);
  if (!all.length) return frame(title, `<div class="src">${getLang() === "en" ? "No numeric data" : "Aucune donnée numérique"}</div>`);
  const [x0, x1] = range(all.map((p) => p[0]));
  let [y0, y1] = yDomain || range(all.map((p) => p[1]));
  if (!yDomain) { const pad = (y1 - y0) * 0.06; y0 -= pad; y1 += pad; }
  const X = (v) => 56 + ((v - x0) / (x1 - x0)) * 328;
  const Y = (v) => 190 - ((v - y0) / (y1 - y0)) * 174;
  const pid = `cf-hl-${++uid}`;
  const grid = ticks(y0, y1).map((t) =>
    `<line x1="56" x2="384" y1="${Y(t)}" y2="${Y(t)}" class="grid"/>` +
    `<text x="50" y="${Y(t) + 4}" text-anchor="end">${fmt(t)}</text>`).join("") +
    ticks(x0, x1).map((t) => `<text x="${X(t)}" y="206" text-anchor="middle">${fmt(t)}</text>`).join("");
  const multi = clean.filter((s) => !s.dashed).length > 1;
  const marks = clean.map((s, idx) => {
    const color = multi && !s.dashed ? SERIES_COLORS[idx % SERIES_COLORS.length] : null;
    const strokeStyle = color ? ` style="stroke:${color}"` : "";
    const fillStyle = color ? ` style="fill:${color}"` : "";
    const pts = s.points.map(([x, y]) => `${X(x).toFixed(1)},${Y(y).toFixed(1)}`);
    /* 45° diagonal hatch area fill under the primary curve */
    let area = "";
    if (s.line && !s.dashed && idx === 0 && s.points.length >= 2) {
      const firstX = X(s.points[0][0]).toFixed(1);
      const lastX = X(s.points[s.points.length - 1][0]).toFixed(1);
      area = `<path class="area-hatch" fill="url(#${pid})" d="M${firstX},190 L${pts.join(" L")} L${lastX},190 Z"/>`;
    }
    const line = s.line ? `<polyline class="${s.dashed ? "fit" : "curve"}"${strokeStyle} points="${pts.join(" ")}"/>` : "";
    const dots = s.dots === false ? "" : s.points.map(([x, y]) =>
      `<circle class="dot"${fillStyle} cx="${X(x).toFixed(1)}" cy="${Y(y).toFixed(1)}" r="4"><title>${s.label ? esc(s.label) + "\n" : ""}${esc(xLabel)}: ${fmt(x)}\n${esc(yLabel)}: ${fmt(y)}</title></circle>`).join("");
    return area + line + dots;
  }).join("");
  const marker = vline && isNum(vline.x) && vline.x >= x0 && vline.x <= x1
    ? `<line class="marker" x1="${X(vline.x)}" x2="${X(vline.x)}" y1="16" y2="190"/>` +
      `<text x="${X(vline.x) + 4}" y="26">${esc(vline.label)}</text>` : "";
  const labeled = clean.map((s, idx) => ({ label: s.label, color: SERIES_COLORS[idx % SERIES_COLORS.length] }))
    .filter((x) => x.label);
  const legend = labeled.length > 1
    ? `<div class="groups">${labeled.map((l) =>
        `<span class="pill" style="border-color:${l.color};color:${l.color}">${esc(l.label)}</span>`).join("")}</div>`
    : "";
  return frame(title, `<svg class="chart" viewBox="0 0 400 228" role="img" aria-label="${esc(title)}">
    ${hatchPattern(pid, "var(--accent)", "0.28")}${grid}<path class="axis" d="M56 16V190H384"/>${marks}${marker}
    <text x="220" y="223" text-anchor="middle">${esc(xLabel)}</text>
    <text transform="translate(11 103) rotate(-90)" text-anchor="middle">${esc(yLabel)}</text></svg>${legend}`, note);
}

/** Pill-rounded capsule bars with 45° diagonal-hatched full-width tracks. items: [[label, value]] */
export function barChart({ title, unit, items, note }) {
  const data = items.filter(([, v]) => isNum(v)).map(([k, v]) => [k, Number(v)]);
  if (!data.length) return frame(title, `<div class="src">${getLang() === "en" ? "No numeric data" : "Aucune donnée numérique"}</div>`);
  const lo = Math.min(0, ...data.map((d) => d[1])), hi = Math.max(0, ...data.map((d) => d[1]));
  const span = hi - lo || 1;
  const X = (v) => 110 + ((v - lo) / span) * 190;
  const pid = `cf-hb-${++uid}`;
  const rows = data.map(([k, v], i) => {
    const y = 8 + i * 30;
    const bx = Math.min(X(0), X(v));
    const bw = Math.max(6, Math.abs(X(v) - X(0)));
    return `<text x="102" y="${y + 13}" text-anchor="end">${esc(k)}</text>` +
      `<rect class="bar-track" x="110" y="${y}" height="18" width="190" rx="9" fill="url(#${pid})"/>` +
      `<rect class="bar" x="${bx.toFixed(1)}" y="${y}" height="18" width="${bw.toFixed(1)}" rx="9"><title>${esc(k)}: ${fmt(v)} ${esc(unit)}</title></rect>` +
      `<text x="308" y="${y + 13}">${fmt(v)}</text>`;
  }).join("");
  const h = data.length * 30 + 30;
  return frame(title, `<svg class="chart" viewBox="0 0 400 ${h}" role="img" aria-label="${esc(title)}">
    ${hatchPattern(pid, "var(--text)", "0.24")}${rows}<line class="axis" x1="${X(0)}" x2="${X(0)}" y1="2" y2="${h - 24}"/>
    <text x="205" y="${h - 6}" text-anchor="middle">${esc(unit)}</text></svg>`, note);
}

/** Least-squares straight line through [[x, y]], returned as its two end points. */
export function fitLine(points) {
  const n = points.length;
  const mx = points.reduce((a, p) => a + p[0], 0) / n;
  const my = points.reduce((a, p) => a + p[1], 0) / n;
  const sxx = points.reduce((a, p) => a + (p[0] - mx) ** 2, 0);
  if (!sxx) return [];
  const slope = points.reduce((a, p) => a + (p[0] - mx) * (p[1] - my), 0) / sxx;
  const [x0, x1] = range(points.map((p) => p[0]));
  return [x0, x1].map((x) => [x, my + slope * (x - mx)]);
}
