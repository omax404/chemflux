/** Live bilingual English / French dictionary (100% offline, zero reload). */
const LANG_KEY = "chemflux.lang";

const DICT = {
  en: {
    // Topbar
    "smiles-placeholder": "Name (aspirin, caffeine…) or SMILES",
    "btn-load": "Load",
    "btn-focus": "Focus",
    "btn-prefs": "Settings",
    "btn-save-notebook": "Save",
    "theme-dark": "Dark",
    "theme-light": "Light",
    "health-ready": "Ready",
    "health-offline": "Offline",
    "tool-title-default": "Inspector",
    // Sidebar sections
    "sec-mol-label": "Molecule",
    "sec-calc-label": "Calculations",
    "sec-lab-label": "Laboratory",
    "sec-book-label": "Notebook",
    "sec-ext-label": "External",
    // Sidebar tools
    "btn-analyse": "Analysis",
    "btn-compare": "Compare (A vs B)",
    "btn-stereo": "CIP Stereochemistry",
    "btn-3d": "3D View",
    "btn-torsion": "Torsion Energy",
    "btn-predict": "Possible Reactions",
    "btn-mechgen": "Free Mechanism",
    "btn-retro": "Retrosynthesis",
    "btn-spectro": "Spectroscopy",
    "btn-huckel": "π Orbitals (Hückel)",
    "btn-search": "Library",
    "btn-stoich": "Stoichiometry",
    "btn-thermo": "Thermodynamics",
    "btn-equilibrium": "Equilibria",
    "btn-kinetics": "Kinetics",
    "btn-bench": "Lab Bench",
    "btn-tp": "Organic Lab",
    "btn-mech": "Mechanisms",
    "btn-lab": "Mixtures",
    "btn-titrate": "Titration",
    "btn-load-notebook": "Notebooks",
    "ext-atomsim": "AtomSim Spectra",
    // Start panel
    "start-samples": "Quick samples",
    "start-hint": "Click to load",
    "start-shortcuts": "Shortcuts",
    "sc-search": "Quick search",
    "sc-sidebar": "Toggle sidebar",
    "sc-inspector": "Toggle inspector",
    "sc-prefs": "Customize workspace",
    "sc-focus": "Focus mode (editor only)",
    "start-note": "Draw a structure on the left or pick a sample, then choose a tool from the menu.",
    "sample-aspirin": "Aspirin",
    "sample-caffeine": "Caffeine",
    "sample-ethanol": "Ethanol",
    "sample-benzene": "Benzene",
    "sample-acetic": "Acetic acid",
    // Prefs modal
    "prefs-title": "Customize workspace",
    "pref-reset": "Reset",
    "btn-close-prefs": "Done",
    "pref-lang-lbl": "Language",
    "pref-scale-lbl": "Text scale",
    "pref-btnsize-lbl": "Button size",
    "size-s": "Compact",
    "size-m": "Default",
    "size-l": "Large",
    "pref-btnshape-lbl": "Corner style",
    "shape-8": "Crisp",
    "shape-12": "Smooth",
    "shape-16": "Soft",
    "shape-999": "Pill",
    "pref-accent-lbl": "Accent color",
    "ac-orange": "Orange",
    "ac-cobalt": "Cobalt",
    "ac-emerald": "Emerald",
    "ac-mono": "Neutral",
    "pref-grid-lbl": "Canvas surface",
    "grid-dots": "Dots",
    "grid-lines": "Grid",
    "grid-plain": "Plain",
    "pref-sidebar-w-lbl": "Sidebar width",
    "pref-inspector-w-lbl": "Inspector width",
    "pref-panels-lbl": "Panels",
    "pref-rail-lbl": "Side rail",
    "pref-menu-lbl": "Tool menu",
    "pref-insp-lbl": "Inspector",
    "pref-sections-lbl": "Menu sections",
    "pref-topbar-lbl": "Top bar",
    "pref-top-search": "Search (Ctrl K)",
    "pref-top-save": "Save",
    "pref-top-theme": "Theme",
    "pref-top-health": "Status indicator",
    // Modals & Palette
    "modal-3d-title": "3D View",
    "btn-spin": "Spin",
    "btn-esp": "ESP Surface",
    "btn-animate": "Animate torsion",
    "btn-close-3d": "Close",
    "modal-chart-title": "Chart",
    "modal-chart-close": "Close",
    "palette-placeholder": "Search tool or molecule…",
    "palette-tool": "Tool",
    "palette-mol": "Molecule",
    // Results
    "copy-smiles": "Copy SMILES",
    "copied": "Copied",
    "dl-title": "Drug-likeness Profile (QED, Bickerton 2012)",
    "dl-viol": "viol.",
    "dl-out": "outside",
    "dl-bbb": "BBB",
    "dl-likely": "likely",
    "dl-low": "low",
    "no-fg": "no common functional groups",
    "warning": "Note",
    "recent-title": "Recent",
    "editor-loading": "Loading structure editor…",
    "editor-unavailable": "Editor unavailable",
    "bench-reagents": "Reagents",
    "bench-solution": "Solution",
    "bench-conc": "Concentration (mol/L)",
    "bench-vol": "Volume (mL)",
    "bench-pour": "Pour into beaker",
    "bench-water": "Add water",
    "bench-burette": "Burette (50 mL)",
    "bench-titrant": "Titrant",
    "bench-titrant-c": "Titrant concentration (mol/L)",
    "bench-drop": "1 drop (0.05 mL)",
    "bench-refill": "Refill burette",
    "bench-indicator": "Indicator",
    "bench-temp": "Temperature",
    "bench-heat-note": "No estimate: weak acid/base reaction enthalpy is not modeled.",
    "bench-undo": "Undo",
    "bench-reset": "Empty beaker",
    "bench-export": "Export CSV",
    "bench-disclaimer": "Model: ideal dilute aqueous solutions, additive volumes, pH and solubility at 25 °C. Not for real lab preparation.",
    "bench-solids": "Precipitates",
    "bench-ions": "In solution",
    "bench-log": "Log",
    "tp-principle": "Principle",
    "tp-observation": "Observation",
    "tp-disclaimer": "Educational simulation of procedure order and lab safety. Does not replace laboratory supervision.",
    "mech-search": "Search…",
    "mech-prev": "Previous",
    "mech-play": "Play",
    "mech-next": "Next",
  },
  fr: {
    "smiles-placeholder": "Nom (aspirine, caféine…) ou SMILES",
    "btn-load": "Charger",
    "btn-focus": "Focus",
    "btn-prefs": "Réglages",
    "btn-save-notebook": "Enregistrer",
    "theme-dark": "Sombre",
    "theme-light": "Clair",
    "health-ready": "Prêt",
    "health-offline": "Hors ligne",
    "tool-title-default": "Inspecteur",
    "sec-mol-label": "Molécule",
    "sec-calc-label": "Calculs",
    "sec-lab-label": "Laboratoire",
    "sec-book-label": "Cahier",
    "sec-ext-label": "Externe",
    "btn-analyse": "Analyse",
    "btn-compare": "Comparer (A vs B)",
    "btn-stereo": "Stéréochimie CIP",
    "btn-3d": "Vue 3D",
    "btn-torsion": "Énergie de torsion",
    "btn-predict": "Réactions possibles",
    "btn-mechgen": "Mécanisme libre",
    "btn-retro": "Rétrosynthèse",
    "btn-spectro": "Spectroscopie",
    "btn-huckel": "Orbitales π (Hückel)",
    "btn-search": "Bibliothèque",
    "btn-stoich": "Stœchiométrie",
    "btn-thermo": "Thermodynamique",
    "btn-equilibrium": "Équilibres",
    "btn-kinetics": "Cinétique",
    "btn-bench": "Paillasse",
    "btn-tp": "TP organique",
    "btn-mech": "Mécanismes",
    "btn-lab": "Mélanges",
    "btn-titrate": "Titrage",
    "btn-load-notebook": "Cahiers",
    "ext-atomsim": "AtomSim Spectres",
    "start-samples": "Échantillons rapides",
    "start-hint": "Cliquer pour charger",
    "start-shortcuts": "Raccourcis",
    "sc-search": "Recherche rapide",
    "sc-sidebar": "Afficher / masquer le menu",
    "sc-inspector": "Afficher / masquer l’inspecteur",
    "sc-prefs": "Personnaliser l’interface",
    "sc-focus": "Mode Focus (éditeur seul)",
    "start-note": "Dessinez une structure à gauche ou chargez un échantillon, puis choisissez un outil dans le menu.",
    "sample-aspirin": "Aspirine",
    "sample-caffeine": "Caféine",
    "sample-ethanol": "Éthanol",
    "sample-benzene": "Benzène",
    "sample-acetic": "Acide acétique",
    "prefs-title": "Personnaliser l’interface",
    "pref-reset": "Réinitialiser",
    "btn-close-prefs": "Fermer",
    "pref-lang-lbl": "Langue",
    "pref-scale-lbl": "Échelle du texte",
    "pref-btnsize-lbl": "Taille des boutons",
    "size-s": "Compact",
    "size-m": "Standard",
    "size-l": "Grand",
    "pref-btnshape-lbl": "Arrondi des boutons",
    "shape-8": "Net",
    "shape-12": "Fluide",
    "shape-16": "Doux",
    "shape-999": "Pilule",
    "pref-accent-lbl": "Couleur d’accent",
    "ac-orange": "Orange",
    "ac-cobalt": "Cobalt",
    "ac-emerald": "Émeraude",
    "ac-mono": "Neutre",
    "pref-grid-lbl": "Fond de l’éditeur",
    "grid-dots": "Points",
    "grid-lines": "Grille",
    "grid-plain": "Uni",
    "pref-sidebar-w-lbl": "Largeur du menu",
    "pref-inspector-w-lbl": "Largeur de l’inspecteur",
    "pref-panels-lbl": "Panneaux",
    "pref-rail-lbl": "Rail latéral",
    "pref-menu-lbl": "Menu des outils",
    "pref-insp-lbl": "Inspecteur",
    "pref-sections-lbl": "Sections du menu",
    "pref-topbar-lbl": "Barre supérieure",
    "pref-top-search": "Recherche (Ctrl K)",
    "pref-top-save": "Enregistrer",
    "pref-top-theme": "Thème",
    "pref-top-health": "Indicateur d’état",
    "modal-3d-title": "Vue 3D",
    "btn-spin": "Rotation",
    "btn-esp": "Surface ESP",
    "btn-animate": "Animer la torsion",
    "btn-close-3d": "Fermer",
    "modal-chart-title": "Graphe",
    "modal-chart-close": "Fermer",
    "palette-placeholder": "Outil ou molécule…",
    "palette-tool": "Outil",
    "palette-mol": "Molécule",
    "copy-smiles": "Copier SMILES",
    "copied": "Copié",
    "dl-title": "Profil pharmacologique (QED, Bickerton 2012)",
    "dl-viol": "viol.",
    "dl-out": "hors seuil",
    "dl-bbb": "BHE (BBB)",
    "dl-likely": "probable",
    "dl-low": "faible",
    "no-fg": "aucun groupe fonctionnel courant",
    "warning": "Attention",
    "recent-title": "Récents",
    "editor-loading": "Chargement de l’éditeur de structures…",
    "editor-unavailable": "Éditeur indisponible",
    "bench-reagents": "Réactifs",
    "bench-solution": "Solution",
    "bench-conc": "Concentration (mol/L)",
    "bench-vol": "Volume (mL)",
    "bench-pour": "Verser dans le bécher",
    "bench-water": "Ajouter de l’eau",
    "bench-burette": "Burette (50 mL)",
    "bench-titrant": "Titrant",
    "bench-titrant-c": "Concentration du titrant (mol/L)",
    "bench-drop": "1 goutte (0,05 mL)",
    "bench-refill": "Remplir la burette",
    "bench-indicator": "Indicateur",
    "bench-temp": "Température",
    "bench-heat-note": "Pas d’estimation : la chaleur d’un acide faible avec une base n’est pas modélisée.",
    "bench-undo": "Annuler",
    "bench-reset": "Vider le bécher",
    "bench-export": "Exporter CSV",
    "bench-disclaimer": "Modèle : solutions aqueuses idéales et diluées, volumes additifs, pH et solubilité à 25 °C. Ne pas utiliser pour préparer une vraie manipulation.",
    "bench-solids": "Précipités",
    "bench-ions": "En solution",
    "bench-log": "Journal",
    "tp-principle": "Principe",
    "tp-observation": "Observation",
    "tp-disclaimer": "Simulation pédagogique de l’ordre des gestes et de la sécurité. Ne remplace pas l’encadrement en laboratoire.",
    "mech-search": "Rechercher…",
    "mech-prev": "Précédent",
    "mech-play": "Lecture",
    "mech-next": "Suivant",
  },
};

let currentLang = "en";

export function getLang() {
  return currentLang;
}

export function t(key) {
  return DICT[currentLang]?.[key] ?? DICT.en[key] ?? key;
}

function setBtnLabel(id, text) {
  const el = document.getElementById(id);
  if (!el) return;
  const svg = el.querySelector("svg");
  if (svg) {
    // Keep leading icon SVG intact, replace only text nodes
    [...el.childNodes].forEach((n) => { if (n.nodeType === 3) n.remove(); });
    el.appendChild(document.createTextNode(text));
  } else {
    el.textContent = text;
  }
}

export function applyLanguage(lang) {
  currentLang = lang === "fr" ? "fr" : "en";
  document.documentElement.lang = currentLang;
  document.documentElement.dataset.lang = currentLang;
  try { localStorage.setItem(LANG_KEY, currentLang); } catch { /* ignore */ }

  // Translate declarative [data-i18n] elements
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n;
    const val = t(key);
    const swatch = el.querySelector(".swatch");
    if (swatch) {
      [...el.childNodes].forEach((n) => { if (n.nodeType === 3) n.remove(); });
      el.appendChild(document.createTextNode(val));
    } else {
      el.textContent = val;
    }
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  });

  // Translate sidebar buttons while preserving SVG icons
  const toolIds = [
    "btn-analyse", "btn-compare", "btn-stereo", "btn-3d", "btn-torsion", "btn-predict",
    "btn-mechgen", "btn-retro", "btn-spectro", "btn-huckel", "btn-search",
    "btn-stoich", "btn-thermo", "btn-equilibrium", "btn-kinetics",
    "btn-bench", "btn-lab", "btn-titrate", "btn-load-notebook",
  ];
  for (const id of toolIds) setBtnLabel(id, t(id));

  // Topbar buttons & theme/health labels
  setBtnLabel("btn-load", t("btn-load"));
  setBtnLabel("btn-focus", t("btn-focus"));
  setBtnLabel("btn-prefs", t("btn-prefs"));
  setBtnLabel("btn-save-notebook", t("btn-save-notebook"));

  const themeBtn = document.getElementById("btn-theme");
  if (themeBtn) {
    const isDark = document.documentElement.dataset.theme === "dark";
    themeBtn.textContent = isDark ? t("theme-light") : t("theme-dark");
  }
  const health = document.getElementById("health");
  if (health) {
    health.textContent = health.classList.contains("bad") ? t("health-offline") : t("health-ready");
  }
  const toolTitle = document.getElementById("tool-title");
  if (toolTitle && (toolTitle.textContent === "Inspecteur" || toolTitle.textContent === "Inspector")) {
    toolTitle.textContent = t("tool-title-default");
  }

  // Sync topbar EN/FR pill buttons & modal lang buttons
  document.querySelectorAll("[data-lang-btn]").forEach((b) => {
    const active = b.dataset.langBtn === currentLang;
    b.classList.toggle("active", active);
    b.setAttribute("aria-pressed", String(active));
  });

  window.dispatchEvent(new CustomEvent("chemflux-lang-change", { detail: { lang: currentLang } }));
}

export function initI18n() {
  const hashLang = new URLSearchParams(location.hash.slice(1)).get("lang");
  let saved = null;
  try { saved = localStorage.getItem(LANG_KEY); } catch { /* ignore */ }
  const initial = (hashLang === "fr" || hashLang === "en") ? hashLang : (saved === "fr" || saved === "en" ? saved : "en");

  document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
    btn.addEventListener("click", () => applyLanguage(btn.dataset.langBtn));
  });

  applyLanguage(initial);
}
