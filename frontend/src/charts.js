/** Small dependency-free SVG charts (offline). Hover a point to read its value.
 *  Output is a plain HTML string, so it also survives the "Recent results" strip. */
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n) => (n === 0 ? "0" : Math.abs(n) >= 1e4 || Math.abs(n) < 1e-2
  ? n.toExponential(1) : String(Number(n.toPrecision(3))));
const isNum = (v) => v !== null && v !== "" && Number.isFinite(Number(v));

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

const frame = (title, body, note) => `<figure class="figure">
  <figcaption><span>${esc(title)}</span><button type="button" class="enlarge-btn">Agrandir</button></figcaption>
  ${body}${note ? `<div class="src">${esc(note)}</div>` : ""}</figure>`;

/** series: [{points: [[x, y]], line: bool, dots: bool, dashed: bool}] */
export function lineChart({ title, xLabel, yLabel, series, vline, note, yDomain }) {
  const clean = series.map((s) => ({ ...s, points: s.points
    .filter(([x, y]) => isNum(x) && isNum(y)).map(([x, y]) => [Number(x), Number(y)]) }));
  const all = clean.flatMap((s) => s.points);
  if (!all.length) return frame(title, '<div class="src">no numeric data to plot</div>');
  const [x0, x1] = range(all.map((p) => p[0]));
  let [y0, y1] = yDomain || range(all.map((p) => p[1]));
  if (!yDomain) { const pad = (y1 - y0) * 0.06; y0 -= pad; y1 += pad; }
  const X = (v) => 56 + ((v - x0) / (x1 - x0)) * 328;
  const Y = (v) => 190 - ((v - y0) / (y1 - y0)) * 174;
  const grid = ticks(y0, y1).map((t) =>
    `<line x1="56" x2="384" y1="${Y(t)}" y2="${Y(t)}" class="grid"/>` +
    `<text x="50" y="${Y(t) + 4}" text-anchor="end">${fmt(t)}</text>`).join("") +
    ticks(x0, x1).map((t) => `<text x="${X(t)}" y="206" text-anchor="middle">${fmt(t)}</text>`).join("");
  const marks = clean.map((s) => {
    const line = s.line ? `<polyline class="${s.dashed ? "fit" : "curve"}" points="${s.points
      .map(([x, y]) => `${X(x)},${Y(y)}`).join(" ")}"/>` : "";
    const dots = s.dots === false ? "" : s.points.map(([x, y]) =>
      `<circle class="dot" cx="${X(x)}" cy="${Y(y)}" r="3.5"><title>${esc(xLabel)}: ${fmt(x)}\n${esc(yLabel)}: ${fmt(y)}</title></circle>`).join("");
    return line + dots;
  }).join("");
  const marker = vline && isNum(vline.x) && vline.x >= x0 && vline.x <= x1
    ? `<line class="marker" x1="${X(vline.x)}" x2="${X(vline.x)}" y1="16" y2="190"/>` +
      `<text x="${X(vline.x) + 4}" y="26">${esc(vline.label)}</text>` : "";
  return frame(title, `<svg class="chart" viewBox="0 0 400 228" role="img" aria-label="${esc(title)}">
    ${grid}<path class="axis" d="M56 16V190H384"/>${marks}${marker}
    <text x="220" y="223" text-anchor="middle">${esc(xLabel)}</text>
    <text transform="translate(11 103) rotate(-90)" text-anchor="middle">${esc(yLabel)}</text></svg>`, note);
}

/** Horizontal bars; negative values extend left of zero. items: [[label, value]] */
export function barChart({ title, unit, items, note }) {
  const data = items.filter(([, v]) => isNum(v)).map(([k, v]) => [k, Number(v)]);
  if (!data.length) return frame(title, '<div class="src">no numeric data to plot</div>');
  const lo = Math.min(0, ...data.map((d) => d[1])), hi = Math.max(0, ...data.map((d) => d[1]));
  const span = hi - lo || 1;
  const X = (v) => 110 + ((v - lo) / span) * 190;
  const rows = data.map(([k, v], i) => {
    const y = 8 + i * 28;
    return `<text x="102" y="${y + 13}" text-anchor="end">${esc(k)}</text>` +
      `<rect class="bar" x="${Math.min(X(0), X(v))}" y="${y}" height="18" width="${Math.max(1, Math.abs(X(v) - X(0)))}"><title>${esc(k)}: ${fmt(v)} ${esc(unit)}</title></rect>` +
      `<text x="308" y="${y + 13}">${fmt(v)}</text>`;
  }).join("");
  const h = data.length * 28 + 30;
  return frame(title, `<svg class="chart" viewBox="0 0 400 ${h}" role="img" aria-label="${esc(title)}">
    ${rows}<line class="axis" x1="${X(0)}" x2="${X(0)}" y1="2" y2="${h - 24}"/>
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
