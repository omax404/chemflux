/** affectUI-inspired vanilla micro-components (100% offline, zero dependencies):
 *  - Stacked Toaster notifications
 *  - Smooth rolling Number Ticker
 *  - Gliding pill Segmented Control indicator
 *  - Right-click Context Menu on molecule cards
 */
import { getLang } from "./i18n.js";

const REDUCED = () => window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

/* ----------------------------------------------------------------- Toaster */
let toastStack = null;

function ensureStack() {
  if (toastStack && document.body.contains(toastStack)) return toastStack;
  toastStack = document.createElement("div");
  toastStack.className = "cf-toaster";
  toastStack.setAttribute("role", "status");
  toastStack.setAttribute("aria-live", "polite");
  document.body.appendChild(toastStack);
  return toastStack;
}

/** Show a brief calm toast notification at bottom-right. */
export function toast(message, tone = "info", duration = 2600) {
  if (!message) return;
  const stack = ensureStack();
  const el = document.createElement("div");
  el.className = `cf-toast cf-toast-${tone}`;
  el.textContent = String(message);
  const dismiss = () => {
    el.classList.add("out");
    setTimeout(() => el.remove(), 180);
  };
  el.addEventListener("click", dismiss);
  stack.appendChild(el);
  requestAnimationFrame(() => el.classList.add("in"));
  while (stack.children.length > 4) stack.firstElementChild?.remove();
  if (duration > 0) setTimeout(dismiss, duration);
}

/* ----------------------------------------------------------- Number Ticker */
const activeTickers = new WeakMap();

/** Smoothly roll a numeric readout to `target` without layout jitter. */
export function animateNumber(el, target, { decimals = 2, suffix = "", duration = 300 } = {}) {
  if (!el) return;
  const num = Number(target);
  if (!Number.isFinite(num)) {
    el.textContent = "--";
    return;
  }
  const prevRaf = activeTickers.get(el);
  if (prevRaf) cancelAnimationFrame(prevRaf);

  const rawPrev = parseFloat(String(el.textContent || "").replace(/[^\d.-]/g, ""));
  if (REDUCED() || !Number.isFinite(rawPrev) || Math.abs(rawPrev - num) < 1e-6) {
    el.textContent = `${num.toFixed(decimals)}${suffix}`;
    return;
  }

  const start = performance.now();
  const tick = (now) => {
    const p = Math.min(1, (now - start) / duration);
    const eased = 1 - (1 - p) ** 3; // ease-out cubic
    const cur = rawPrev + (num - rawPrev) * eased;
    el.textContent = `${cur.toFixed(decimals)}${suffix}`;
    if (p < 1) {
      activeTickers.set(el, requestAnimationFrame(tick));
    } else {
      activeTickers.delete(el);
    }
  };
  activeTickers.set(el, requestAnimationFrame(tick));
}

/* ------------------------------------------------- Segmented Control Glide */
function positionThumb(group) {
  const active = group.querySelector(".active");
  const thumb = group.querySelector(":scope > .seg-thumb");
  if (!active || !thumb) return;
  const gRect = group.getBoundingClientRect();
  if (gRect.width === 0) return;
  const aRect = active.getBoundingClientRect();
  thumb.style.width = `${aRect.width.toFixed(1)}px`;
  thumb.style.transform = `translateX(${(aRect.left - gRect.left - group.clientLeft).toFixed(1)}px)`;
  thumb.style.opacity = "1";
}

function attachGlider(group) {
  if (!group || group.dataset.glider === "1") return;
  group.dataset.glider = "1";
  group.classList.add("has-glider");
  const thumb = document.createElement("span");
  thumb.className = "seg-thumb";
  thumb.setAttribute("aria-hidden", "true");
  group.prepend(thumb);
  requestAnimationFrame(() => positionThumb(group));
  group.addEventListener("click", () => requestAnimationFrame(() => positionThumb(group)));
  const obs = new MutationObserver(() => requestAnimationFrame(() => positionThumb(group)));
  obs.observe(group, { subtree: true, attributes: true, attributeFilter: ["class"] });
}

export function initSegmentedGlider() {
  const groups = document.querySelectorAll(".lang-switch, .seg-group");
  groups.forEach(attachGlider);
  window.addEventListener("resize", () => groups.forEach(positionThumb));
  window.addEventListener("chemflux-lang-change", () => requestAnimationFrame(() => groups.forEach(positionThumb)));
  document.getElementById("modal-prefs")?.addEventListener("click", () => {
    requestAnimationFrame(() => groups.forEach(positionThumb));
  });
}

/* ------------------------------------------------------------ Context Menu */
let ctxMenu = null;

function closeCtxMenu() {
  if (!ctxMenu) return;
  ctxMenu.remove();
  ctxMenu = null;
}

export function initMoleculeContextMenu(loadMolecule) {
  document.addEventListener("contextmenu", (ev) => {
    const mol = ev.target.closest?.(".molecule");
    if (!mol) return;
    const copyBtn = mol.querySelector(".copy-smiles[data-smiles]");
    const smiles = copyBtn?.dataset?.smiles;
    if (!smiles) return;

    ev.preventDefault();
    closeCtxMenu();

    const en = getLang() === "en";
    const menu = document.createElement("div");
    menu.className = "cf-ctx-menu";
    menu.setAttribute("role", "menu");

    const actions = [
      {
        label: en ? "Copy SMILES" : "Copier SMILES",
        run: async () => {
          try {
            await navigator.clipboard.writeText(smiles);
            toast(en ? "SMILES copied" : "SMILES copié", "good");
          } catch {
            toast(smiles, "info", 4000);
          }
        },
      },
      {
        label: en ? "Load in editor" : "Charger dans l'éditeur",
        run: async () => {
          await loadMolecule(smiles);
          toast(en ? "Loaded in editor" : "Chargé dans l'éditeur", "info");
        },
      },
      {
        label: en ? "Analysis" : "Analyse",
        run: async () => {
          await loadMolecule(smiles);
          document.getElementById("btn-analyse")?.click();
        },
      },
      {
        label: en ? "3D View" : "Vue 3D",
        run: async () => {
          await loadMolecule(smiles);
          document.getElementById("btn-3d")?.click();
        },
      },
    ];

    for (const act of actions) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cf-ctx-item";
      btn.setAttribute("role", "menuitem");
      btn.textContent = act.label;
      btn.addEventListener("click", async () => {
        closeCtxMenu();
        await act.run();
      });
      menu.appendChild(btn);
    }

    document.body.appendChild(menu);
    const mw = menu.offsetWidth;
    const mh = menu.offsetHeight;
    const x = Math.min(ev.clientX, window.innerWidth - mw - 10);
    const y = Math.min(ev.clientY, window.innerHeight - mh - 10);
    menu.style.left = `${Math.max(8, x)}px`;
    menu.style.top = `${Math.max(8, y)}px`;
    ctxMenu = menu;
  });

  document.addEventListener("click", (ev) => {
    if (ctxMenu && !ctxMenu.contains(ev.target)) closeCtxMenu();
  });
  window.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") closeCtxMenu();
  });
  window.addEventListener("scroll", closeCtxMenu, true);
}

/* ---------------------------------------------------- Sortable Data Tables */
function initSortableTables() {
  document.addEventListener("click", (ev) => {
    const th = ev.target.closest?.("#results table th");
    if (!th) return;
    const table = th.closest("table");
    const tbody = table?.querySelector("tbody");
    const headerRow = th.parentElement;
    if (!tbody || !headerRow) return;
    const colIdx = [...headerRow.children].indexOf(th);
    if (colIdx < 0) return;

    const prevDir = th.dataset.sortDir === "asc" ? "desc" : "asc";
    [...headerRow.children].forEach((h) => delete h.dataset.sortDir);
    th.dataset.sortDir = prevDir;

    const rows = [...tbody.querySelectorAll("tr")];
    rows.sort((ra, rb) => {
      const ta = (ra.children[colIdx]?.textContent || "").trim();
      const tb = (rb.children[colIdx]?.textContent || "").trim();
      const na = parseFloat(ta.replace(/[^\d.-]/g, ""));
      const nb = parseFloat(tb.replace(/[^\d.-]/g, ""));
      const cmp = (Number.isFinite(na) && Number.isFinite(nb))
        ? na - nb
        : ta.localeCompare(tb, undefined, { sensitivity: "base" });
      return prevDir === "asc" ? cmp : -cmp;
    });
    tbody.replaceChildren(...rows);
  });
}

/* -------------------------------------------------------- Tag Input Chips */
function enhanceTagInput(input) {
  if (!input || input.dataset.tagged === "1") return;
  input.dataset.tagged = "1";
  const wrap = document.createElement("div");
  wrap.className = "cf-tag-strip";
  input.insertAdjacentElement("afterend", wrap);

  const renderChips = () => {
    const parts = input.value.split(",").map((s) => s.trim()).filter(Boolean);
    wrap.replaceChildren(...parts.map((part, idx) => {
      const chip = document.createElement("span");
      chip.className = "cf-tag-chip";
      const txt = document.createElement("span");
      txt.textContent = part;
      const rm = document.createElement("button");
      rm.type = "button";
      rm.className = "cf-tag-rm";
      rm.setAttribute("aria-label", `Remove ${part}`);
      rm.textContent = "×";
      rm.addEventListener("click", () => {
        const next = parts.filter((_, i) => i !== idx);
        input.value = next.join(", ");
        input.dispatchEvent(new Event("input", { bubbles: true }));
        renderChips();
      });
      chip.append(txt, rm);
      return chip;
    }));
  };

  input.addEventListener("input", renderChips);
  renderChips();
}

function initTagInputs() {
  const formRoot = document.getElementById("tool-form");
  if (!formRoot) return;
  const scan = () => {
    formRoot.querySelectorAll('input[name="amounts"], input[name="initial"], input[name="concentrations"]').forEach(enhanceTagInput);
  };
  new MutationObserver(scan).observe(formRoot, { childList: true, subtree: true });
  scan();
}

export function initUiFx(loadMolecule) {
  initSegmentedGlider();
  initMoleculeContextMenu(loadMolecule);
  initSortableTables();
  initTagInputs();
}
