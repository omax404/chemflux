/** One-click print-ready PDF/HTML report & CSV table export (100% offline). */
import { getLang } from "./i18n.js";
import { toast } from "./ui-fx.js";

export function exportInspectorCsv() {
  const table = document.querySelector("#results table");
  const en = getLang() === "en";
  if (!table) {
    toast(en ? "No table to export" : "Aucun tableau à exporter", "warn");
    return;
  }
  const rows = [...table.querySelectorAll("tr")].map((tr) =>
    [...tr.querySelectorAll("th, td")].map((cell) => {
      const txt = cell.innerText.replace(/\s+/g, " ").trim().replace(/"/g, '""');
      return `"${txt}"`;
    }).join(","),
  );
  const blob = new Blob([rows.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  const title = (document.getElementById("tool-title")?.textContent || "chemflux").trim().toLowerCase().replace(/[^a-z0-9]+/g, "-");
  a.href = url;
  a.download = `chemflux-${title || "report"}.csv`;
  a.click();
  URL.revokeObjectURL(url);
  toast(en ? "CSV exported" : "CSV exporté", "good");
}

export function exportInspectorReport() {
  const results = document.getElementById("results");
  const en = getLang() === "en";
  if (!results || !results.textContent.trim() || results.querySelector(".empty")) {
    toast(en ? "Run a tool before exporting" : "Lancez un outil avant d’exporter", "warn");
    return;
  }
  const title = document.getElementById("tool-title")?.textContent?.trim() || "ChemFlux Report";
  const dateStr = new Date().toLocaleDateString(en ? "en-GB" : "fr-FR", {
    year: "numeric", month: "short", day: "numeric",
  });
  const win = window.open("", "_blank", "width=860,height=980");
  if (!win) {
    toast(en ? "Pop-up blocked — allow pop-ups to print PDF" : "Fenêtre bloquée — autorisez les pop-ups pour imprimer", "warn", 3500);
    return;
  }
  win.document.write(`<!doctype html>
<html lang="${en ? "en" : "fr"}">
<head>
  <meta charset="utf-8" />
  <title>ChemFlux — ${title}</title>
  <style>
    * { box-sizing: border-box; }
    body { font: 13px/1.45 "IBM Plex Sans", "Segoe UI", system-ui, sans-serif; color: #171715; background: #fff; margin: 28px 32px; }
    header { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid #171715; padding-bottom: 10px; margin-bottom: 18px; }
    header h1 { margin: 0; font-size: 20px; letter-spacing: -0.02em; }
    header span { font: 500 12px monospace; color: #4E4E49; }
    .card { border: 1px solid #DCDCD5; border-radius: 12px; padding: 14px; margin-bottom: 14px; break-inside: avoid; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 8px; }
    th, td { padding: 6px 6px; border-bottom: 1px solid #E5E5DF; text-align: left; }
    td.v, th.v { text-align: right; font-family: monospace; white-space: nowrap; }
    .unit { color: #686862; font-size: 11px; }
    .sheet { border: 1px solid #DCDCD5; border-radius: 8px; padding: 8px; display: flex; justify-content: center; margin-bottom: 8px; }
    .sheet svg, .radar-svg, .chart { max-width: 100%; height: auto; max-height: 220px; }
    .badge, .pill { display: inline-block; padding: 2px 8px; border: 1px solid #C4C4BC; border-radius: 999px; font: 600 10px monospace; text-transform: uppercase; white-space: nowrap; }
    .groups { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
    .cmp-sheets { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 10px; }
    .cmp-radar-wrap { display: flex; flex-direction: column; align-items: center; margin: 10px 0; }
    .cmp-legend { display: flex; gap: 16px; font: 500 11px monospace; }
    .cmp-poly-b { fill: rgba(78,78,73,0.14); stroke: #4E4E49; stroke-width: 1.8; stroke-dasharray: 4 3; }
    .radar-mol { fill: rgba(242,86,35,0.22); stroke: #F25623; stroke-width: 2; }
    .radar-ring { fill: none; stroke: #C4C4BC; }
    button, .copy-smiles, .enlarge-btn, .learn-btn { display: none !important; }
    .src { font: 400 11px monospace; color: #686862; margin-top: 8px; }
    @media print { body { margin: 12mm; } }
  </style>
</head>
<body>
  <header><h1>ChemFlux — ${title}</h1><span>${dateStr}</span></header>
  ${results.innerHTML}
  <script>window.addEventListener("load", () => { setTimeout(() => window.print(), 180); });</script>
</body>
</html>`);
  win.document.close();
}
