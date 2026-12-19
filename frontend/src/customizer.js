/** Workspace customizer: live drag splitters, text scale, accent, canvas surface, and focus shortcuts. */
const KEY = "chemflux.prefs.v4";

const DEFAULTS = {
  scale: 100,        // 90 | 100 | 110
  sidebarW: 222,     // 170..320
  inspectorW: 440,   // 320..680
  showSidebar: true,
  showInspector: true,
  accent: "orange",  // orange | cobalt | emerald | mono
  grid: "dots",      // dots | lines | plain
};

const ACCENTS = {
  orange: { light: "#F25623", dark: "#F25623", tintL: "rgba(242,86,35,0.10)", tintD: "rgba(242,86,35,0.16)", borderL: "rgba(242,86,35,0.36)", borderD: "rgba(242,86,35,0.45)" },
  cobalt: { light: "#2563EB", dark: "#4F86FF", tintL: "rgba(37,99,235,0.10)", tintD: "rgba(79,134,255,0.18)", borderL: "rgba(37,99,235,0.34)", borderD: "rgba(79,134,255,0.46)" },
  emerald: { light: "#15803D", dark: "#34D399", tintL: "rgba(21,128,61,0.10)", tintD: "rgba(52,211,153,0.16)", borderL: "rgba(21,128,61,0.34)", borderD: "rgba(52,211,153,0.44)" },
  mono: { light: "#171717", dark: "#EDEDEA", tintL: "rgba(23,23,23,0.08)", tintD: "rgba(237,237,234,0.14)", borderL: "rgba(23,23,23,0.28)", borderD: "rgba(237,237,234,0.34)" },
};

const $ = (id) => document.getElementById(id);

function setRangeFill(input) {
  if (!input) return;
  const min = Number(input.min || 0);
  const max = Number(input.max || 100);
  const val = Number(input.value || min);
  const pct = max > min ? ((val - min) / (max - min)) * 100 : 0;
  input.style.setProperty("--fill", `${pct.toFixed(2)}%`);
}

function loadPrefs() {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || "null");
    if (!raw || typeof raw !== "object") return structuredClone(DEFAULTS);
    return { ...structuredClone(DEFAULTS), ...raw };
  } catch {
    return structuredClone(DEFAULTS);
  }
}

function savePrefs(p) {
  try { localStorage.setItem(KEY, JSON.stringify(p)); } catch { /* ignore */ }
}

export function initCustomizer() {
  let prefs = loadPrefs();
  const root = document.documentElement;
  const dialog = $("modal-prefs");

  function apply() {
    const isDark = root.dataset.theme === "dark";
    const ac = ACCENTS[prefs.accent] || ACCENTS.orange;

    root.style.setProperty("--ui-scale", String(prefs.scale / 100));
    root.style.setProperty("--fs-base", `${(13.5 * prefs.scale / 100).toFixed(2)}px`);
    root.style.setProperty("--fs-sm", `${(12.5 * prefs.scale / 100).toFixed(2)}px`);
    root.style.setProperty("--fs-xs", `${(11 * prefs.scale / 100).toFixed(2)}px`);
    root.style.setProperty("--sidebar-w", `${prefs.sidebarW}px`);
    root.style.setProperty("--inspector-w", `${prefs.inspectorW}px`);

    root.style.setProperty("--accent", isDark ? ac.dark : ac.light);
    root.style.setProperty("--on-accent", prefs.accent === "mono" && isDark ? "#171717" : "#FFFFFF");
    root.style.setProperty("--tint", isDark ? ac.tintD : ac.tintL);
    root.style.setProperty("--tint-border", isDark ? ac.borderD : ac.borderL);

    root.dataset.grid = prefs.grid;
    root.classList.toggle("hide-sidebar", !prefs.showSidebar);
    root.classList.toggle("hide-inspector", !prefs.showInspector);

    const focusOn = !prefs.showSidebar && !prefs.showInspector;
    $("btn-focus")?.classList.toggle("active", focusOn);

    syncDialogControls();
    savePrefs(prefs);
  }

  function syncDialogControls() {
    if (!dialog) return;
    dialog.querySelectorAll("[data-pref-group]").forEach((btn) => {
      const g = btn.dataset.prefGroup;
      const v = btn.dataset.prefVal;
      btn.classList.toggle("active", String(prefs[g]) === String(v));
    });
  }

  /* Live drag-to-resize splitters */
  function bindSplitter(el, key, min, max, dir) {
    if (!el) return;
    let dragging = false, startX = 0, startW = 0;

    el.addEventListener("pointerdown", (ev) => {
      dragging = true;
      startX = ev.clientX;
      startW = prefs[key];
      el.classList.add("dragging");
      el.setPointerCapture(ev.pointerId);
      document.body.style.userSelect = "none";
      document.body.style.cursor = "col-resize";
    });
    el.addEventListener("pointermove", (ev) => {
      if (!dragging) return;
      const dx = (ev.clientX - startX) * dir;
      prefs[key] = Math.round(Math.max(min, Math.min(max, startW + dx)));
      root.style.setProperty(key === "sidebarW" ? "--sidebar-w" : "--inspector-w", `${prefs[key]}px`);
    });
    const end = () => {
      if (!dragging) return;
      dragging = false;
      el.classList.remove("dragging");
      document.body.style.userSelect = "";
      document.body.style.cursor = "";
      apply();
    };
    el.addEventListener("pointerup", end);
    el.addEventListener("pointercancel", end);
    el.addEventListener("dblclick", () => {
      prefs[key] = DEFAULTS[key];
      apply();
    });
  }

  bindSplitter($("split-left"), "sidebarW", 170, 320, 1);
  bindSplitter($("split-right"), "inspectorW", 320, 680, -1);

  /* Dialog wiring */
  const openPrefs = () => {
    if (!dialog) return;
    syncDialogControls();
    if (!dialog.open) dialog.showModal();
  };
  $("btn-prefs")?.addEventListener("click", openPrefs);
  $("btn-close-prefs")?.addEventListener("click", () => dialog?.close());

  const toggleFocus = () => {
    const focusOn = !prefs.showSidebar && !prefs.showInspector;
    prefs.showSidebar = focusOn;
    prefs.showInspector = focusOn;
    apply();
  };
  $("btn-focus")?.addEventListener("click", toggleFocus);

  if (dialog) {
    dialog.addEventListener("click", (ev) => {
      if (ev.target === dialog) dialog.close();
      const btn = ev.target.closest("[data-pref-group]");
      if (!btn) return;
      const g = btn.dataset.prefGroup;
      const v = btn.dataset.prefVal;
      prefs[g] = g === "scale" ? Number(v) : v;
      apply();
    });

    $("pref-reset")?.addEventListener("click", () => {
      prefs = structuredClone(DEFAULTS);
      apply();
    });
  }

  /* Keep mechanism timeline slider fill synced */
  const mechSlider = $("mech-slider");
  if (mechSlider) {
    setRangeFill(mechSlider);
    mechSlider.addEventListener("input", () => setRangeFill(mechSlider));
  }

  /* Keyboard shortcuts (capture phase so Ketcher cannot swallow them; QWERTY + AZERTY safe) */
  window.addEventListener("keydown", (ev) => {
    const mod = ev.ctrlKey || ev.metaKey;
    const k = (ev.key || "").toLowerCase();
    const code = ev.code || "";
    const inEditable = ev.target instanceof HTMLElement &&
      (ev.target.tagName === "INPUT" || ev.target.tagName === "TEXTAREA" || ev.target.isContentEditable);

    if (mod && !ev.altKey && (k === "," || code === "Comma")) {
      ev.preventDefault();
      ev.stopPropagation();
      if (dialog?.open) dialog.close(); else openPrefs();
    } else if (mod && !ev.altKey && !ev.shiftKey && (k === "b" || code === "KeyB")) {
      if (inEditable) return;
      ev.preventDefault();
      ev.stopPropagation();
      prefs.showSidebar = !prefs.showSidebar;
      apply();
    } else if (mod && !ev.altKey && !ev.shiftKey && (k === "i" || code === "KeyI")) {
      if (inEditable) return;
      ev.preventDefault();
      ev.stopPropagation();
      prefs.showInspector = !prefs.showInspector;
      apply();
    } else if (mod && !ev.altKey && !ev.shiftKey && (k === "s" || code === "KeyS")) {
      ev.preventDefault();
      ev.stopPropagation();
      $("btn-save-notebook")?.click();
    } else if (ev.altKey && !mod && (k === "f" || code === "KeyF")) {
      ev.preventDefault();
      ev.stopPropagation();
      toggleFocus();
    }
  }, true);

  /* Re-apply accent polarity whenever theme toggles */
  const obs = new MutationObserver(() => apply());
  obs.observe(root, { attributes: true, attributeFilter: ["data-theme"] });

  apply();
}
