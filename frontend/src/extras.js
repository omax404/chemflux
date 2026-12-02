/** Menu icons, Ctrl+K quick search, example molecules and tool links (#tool=kinetics&run=1). */
import { MOLECULES } from "./catalog.js";

const ICONS = {
  "btn-analyse": "M4 20V4M4 20h16M9 16v-4M13 16V8M17 16v-6",
  "btn-3d": "M12 3l8 4.5v9L12 21l-8-4.500v-9zM4 7.500l8 4.500 8-4.500M12 12v9",
  "btn-torsion": "M3 12c3-10 6-10 9 0s6 10 9 0",
  "btn-predict": "M4 12h15M13 6l6 6-6 6",
  "btn-search": "M11 4a7 7 0 100 14 7 7 0 000-14zM16 16l5 5",
  "btn-thermo": "M10 14V5a2 2 0 014 0v9a4 4 0 11-4 0z",
  "btn-equilibrium": "M4 9h15l-4-4M20 15H5l4 4",
  "btn-kinetics": "M4 5c3 11 8 13 16 14M4 3v18h17",
  "btn-bench": "M5 3h14M7 3v16a2 2 0 002 2h6a2 2 0 002-2V3M7 13h10",
  "btn-lab": "M9 3h6M10 3v6L5 19a1.500 1.500 0 001.400 2h11.200A1.500 1.500 0 0019 19L14 9V3M8 15h8",
  "btn-titrate": "M4 20c10 0 6-16 16-16",
  "btn-tp": "M9 3h6M12 3v7M7 21h10M12 10a5.500 5.500 0 100 11 5.500 5.500 0 000-11z",
  "btn-mech": "M5 17c0-8 6-12 13-10M14 4l5 3-4 4M5 20h.01",
  "btn-load-notebook": "M6 3h13v18H6zM6 3v18M3 7h3M3 12h3M3 17h3",
};

const $ = (id) => document.getElementById(id);

export function initExtras(loadMolecule) {
  for (const [id, path] of Object.entries(ICONS)) {
    $(id).insertAdjacentHTML("afterbegin",
      `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`);
  }

  /* example molecules in the empty results panel */
  const wanted = ["aspirin", "caffeine", "ethanol", "benzene", "acetic acid"];
  const examples = MOLECULES.filter((m) => wanted.includes(m.name.toLowerCase()));
  const empty = document.querySelector("#results .empty");
  for (const molecule of examples) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "example";
    button.textContent = { aspirin: "aspirine", caffeine: "caféine", ethanol: "éthanol", benzene: "benzène", "acetic acid": "acide acétique" }[molecule.name.toLowerCase()] || molecule.name;
    button.addEventListener("click", () => loadMolecule(molecule.smiles));
    empty?.append(button);
  }

  /* quick search */
  const dialog = $("palette"), input = $("palette-input"), list = $("palette-list");
  const items = [
    ...Object.keys(ICONS).map((id) => ({ label: $(id).textContent.trim(), kind: "Outil", run: () => $(id).click() })),
    ...MOLECULES.map((m) => ({ label: m.name, kind: "Molécule", run: () => loadMolecule(m.smiles) })),
  ];
  let matches = [], active = 0;
  const choose = (item) => { if (item) { dialog.close(); item.run(); } };
  const render = () => {
    list.replaceChildren(...matches.map((item, i) => {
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
      return li;
    }));
    list.querySelector(".active")?.scrollIntoView({ block: "nearest" });
  };
  const filter = () => {
    const query = input.value.trim().toLowerCase();
    matches = items.filter((i) => i.label.toLowerCase().includes(query)).slice(0, 30);
    active = 0;
    render();
  };
  const open = () => { if (!dialog.open) { input.value = ""; filter(); dialog.showModal(); input.focus(); } };
  $("btn-palette").addEventListener("click", open);
  window.addEventListener("keydown", (ev) => {
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") {
      ev.preventDefault();
      ev.stopPropagation();
      open();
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

  /* tool links: only calculator tools, which need no drawing */
  const link = new URLSearchParams(location.hash.slice(1));
  const target = ["thermo", "equilibrium", "kinetics", "lab", "titrate"].find((t) => t === link.get("tool"));
  if (target) {
    $(`btn-${target}`).click();
    if (link.get("run") === "1") $("tool-form").querySelector("form")?.requestSubmit();
  }
}
