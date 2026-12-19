/** Menu icons, Ctrl+K quick search, and minimal quick-start inspector. */
import { MOLECULES } from "./catalog.js";
import { t } from "./i18n.js";

const ICONS = {
  "btn-analyse": "M4 20V4M4 20h16M9 16v-4M13 16V8M17 16v-6",
  "btn-compare": "M9 4H5a1 1 0 00-1 1v14a1 1 0 001 1h4M15 4h4a1 1 0 011 1v14a1 1 0 01-1 1h-4M12 2v20",
  "btn-stereo": "M12 3v18M5 8l7 4 7-4M5 16l7-4 7 4",
  "btn-3d": "M12 3l8 4.5v9L12 21l-8-4.500v-9zM4 7.500l8 4.500 8-4.500M12 12v9",
  "btn-torsion": "M3 12c3-10 6-10 9 0s6 10 9 0",
  "btn-predict": "M4 12h15M13 6l6 6-6 6",
  "btn-mechgen": "M4 17c3-9 9-12 15-8M16 5l4 4-5 2M4 20h16",
  "btn-retro": "M20 12H5M11 6l-6 6 6 6M16 7l4 5-4 5",
  "btn-spectro": "M3 6h4l2 12 2-9 2 6 2-3h6",
  "btn-huckel": "M5 18h14M7 12h10M9 6h6M12 18V6",
  "btn-search": "M11 4a7 7 0 100 14 7 7 0 000-14zM16 16l5 5",
  "btn-stoich": "M12 3v18M5 8h14M6 8l-3 6h6l-3-6zM18 8l-3 6h6l-3-6zM8 21h8",
  "btn-thermo": "M10 14V5a2 2 0 014 0v9a4 4 0 11-4 0z",
  "btn-equilibrium": "M4 9h15l-4-4M20 15H5l4 4",
  "btn-kinetics": "M4 5c3 11 8 13 16 14M4 3v18h17",
  "btn-bench": "M5 3h14M7 3v16a2 2 0 002 2h6a2 2 0 002-2V3M7 13h10",
  "btn-lab": "M9 3h6M10 3v6L5 19a1.500 1.500 0 001.400 2h11.200A1.500 1.500 0 0019 19L14 9V3M8 15h8",
  "btn-titrate": "M4 20c10 0 6-16 16-16",
};

const QUICK_SAMPLES = [
  { key: "aspirin", i18n: "sample-aspirin", formula: "C₉H₈O₄" },
  { key: "caffeine", i18n: "sample-caffeine", formula: "C₈H₁₀N₄O₂" },
  { key: "ethanol", i18n: "sample-ethanol", formula: "C₂H₆O" },
  { key: "benzene", i18n: "sample-benzene", formula: "C₆H₆" },
  { key: "acetic acid", i18n: "sample-acetic", formula: "C₂H₄O₂" },
];

const $ = (id) => document.getElementById(id);

export function initExtras(loadMolecule) {
  for (const [id, path] of Object.entries(ICONS)) {
    $(id)?.insertAdjacentHTML("afterbegin",
      `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`);
  }

  /* Minimal quick-start panel: samples only, zero filler */
  const empty = document.querySelector("#results .empty");
  if (empty) {
    empty.innerHTML = `
      <div class="start-card">
        <div class="start-head">
          <span data-i18n="start-samples">${t("start-samples")}</span>
        </div>
        <div class="hw-samples" id="quick-samples"></div>
      </div>
    `;

    const grid = empty.querySelector("#quick-samples");
    for (const s of QUICK_SAMPLES) {
      const mol = MOLECULES.find((m) => m.name.toLowerCase() === s.key);
      if (!mol) continue;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "example sample-row";
      btn.innerHTML = `
        <span class="sample-name" data-i18n="${s.i18n}">${t(s.i18n)}</span>
        <span class="sample-formula">${s.formula}</span>
      `;
      btn.addEventListener("click", () => loadMolecule(mol.smiles));
      grid.append(btn);
    }
  }

  /* Quick search palette (Ctrl+K) */
  const dialog = $("palette"), input = $("palette-input"), list = $("palette-list");
  const getItems = () => [
    ...Object.keys(ICONS).filter((id) => $(id)).map((id) => ({
      label: $(id).textContent.trim(), kind: t("palette-tool"), group: "tool", run: () => $(id).click(),
    })),
    ...MOLECULES.map((m) => ({ label: m.name, kind: t("palette-mol"), group: "mol", run: () => loadMolecule(m.smiles) })),
  ];
  let matches = [], active = 0;
  const choose = (item) => { if (item) { dialog.close(); item.run(); } };
  const render = () => {
    const nodes = [];
    let lastGroup = null;
    matches.forEach((item, i) => {
      if (item.group !== lastGroup) {
        const hdr = document.createElement("li");
        hdr.className = "palette-group";
        hdr.setAttribute("role", "presentation");
        hdr.textContent = item.group === "tool" ? t("palette-tool") : t("palette-mol");
        nodes.push(hdr);
        lastGroup = item.group;
      }
      const li = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = i === active ? "active" : "";
      const name = document.createElement("span"), kind = document.createElement("small");
      name.textContent = item.label;
      kind.textContent = item.kind;
      button.append(name, kind);
      button.addEventListener("click", () => choose(item));
      li.append(button);
      nodes.push(li);
    });
    list.replaceChildren(...nodes);
    list.querySelector(".active")?.scrollIntoView({ block: "nearest" });
  };
  const filter = () => {
    const query = input.value.trim().toLowerCase();
    matches = getItems().filter((i) => i.label.toLowerCase().includes(query)).slice(0, 30);
    active = 0;
    render();
  };
  const open = () => { if (!dialog.open) { input.value = ""; filter(); dialog.showModal(); input.focus(); } };
  $("btn-palette")?.addEventListener("click", open);
  window.addEventListener("keydown", (ev) => {
    const k = (ev.key || "").toLowerCase();
    if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && (k === "k" || ev.code === "KeyK")) {
      ev.preventDefault();
      ev.stopPropagation();
      if (dialog.open) dialog.close(); else open();
    }
  }, true);
  input.addEventListener("input", filter);
  input.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
      ev.preventDefault();
      const step = ev.key === "ArrowDown" ? 1 : -1;
      active = (active + step + matches.length) % (matches.length || 1);
      render();
    } else if (ev.key === "Enter") { ev.preventDefault(); choose(matches[active]); }
  });

  /* Direct tool hash links */
  const link = new URLSearchParams(location.hash.slice(1));
  const target = ["stoich", "thermo", "equilibrium", "kinetics", "lab", "titrate"].find((k) => k === link.get("tool"));
  if (target) {
    $(`btn-${target}`)?.click();
    if (link.get("run") === "1") $("tool-form").querySelector("form")?.requestSubmit();
  }
}
