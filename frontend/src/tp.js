/** Practical organic chemistry bench (UI in French, like the course).
 *  It teaches procedure and safety order. It does not simulate kinetics, yields or VLE. */
import liquidsCsv from "../../data/tp_liquids.csv?raw";
import { parseCsv } from "./catalog.js";
import * as art from "./tp-art.js";
import { refluxProblems, distillationProblems, phaseOrder, boilingOrder, advance, esterYield } from "./tp-logic.js";
import { TESTS } from "./tp-tests.js";

const L = Object.fromEntries(parseCsv(liquidsCsv).map((r) => [r.id, r]));
const $ = (id) => document.getElementById(id);
const fr = (v, d) => (d === undefined ? String(v) : Number(v).toFixed(d)).replace(".", ",");

/* ---- state, one object per station so switching tabs keeps progress ---- */
const fresh = {
  reflux: () => ({ pumice: false, catalyst: false, water: false, inlet: "haut", topOpen: true, raised: false, heating: false }),
  decant: () => ({ solvent: "ether", done: 0 }),
  buchner: () => ({ done: 0, pump: false, hose: true }),
  distil: () => ({ a: "ethyl_acetate", b: "acetic_acid", mode: "fractionnée", fill: 0.5, pumice: false, water: false, inlet: "haut", open: true, heating: false, collected: false }),
  recryst: () => ({ done: 0 }),
  dry: () => ({ added: 0 }),
  charac: () => ({ solid: "benzoic_acid", mp: "", liquid: "ethyl_acetate", nd: "" }),
  tests: () => ({ test: 0, poured: false }),
  yield: () => ({ acidMl: "20", ethanolMl: "10", productMl: "7.5" }),
};
const S = Object.fromEntries(Object.entries(fresh).map(([k, f]) => [k, f()]));
let station = "reflux", message = null;
const say = (text, bad = false) => { message = { text, bad }; };

const button = (act, text, primary) => `<button type="button" class="btn${primary ? " primary" : ""}" data-act="${act}">${text}</button>`;
const check = (key, text) => `<label class="tp-check"><input type="checkbox" data-key="${key}"${S[station][key] ? " checked" : ""}/> ${text}</label>`;
const select = (key, text, items) => `<label>${text}<select data-key="${key}">${items.map(([v, t]) =>
  `<option value="${v}"${String(S[station][key]) === String(v) ? " selected" : ""}>${t}</option>`).join("")}</select></label>`;
const input = (key, text) => `<label>${text}<input data-key="${key}" inputmode="decimal" value="${String(S[station][key]).replace(/"/g, "")}"/></label>`;
const inlet = () => select("inlet", "Arrivée d'eau", [["haut", "par le haut"], ["bas", "par le bas"]]);
const checklist = (steps, done) => `<ol class="tp-steps">${steps.map((s, i) =>
  `<li class="${i < done ? "done" : i === done ? "next" : ""}">${s.label}</li>`).join("")}</ol>`;
const stepButtons = (steps) => [...steps].sort((a, b) => a.label.localeCompare(b.label, "fr"))
  .map((s) => button(`step:${s.id}`, s.label)).join("");

const DECANT = [
  { id: "fill", label: "Verser les deux liquides, robinet fermé, puis boucher" },
  { id: "shake", label: "Agiter en retournant l'ampoule" },
  { id: "degas", label: "Dégazer : ampoule retournée, ouvrir le robinet", why: "Dégazez d'abord : la pression s'accumule pendant l'agitation." },
  { id: "settle", label: "Replacer sur le support et laisser décanter" },
  { id: "unstop", label: "Retirer le bouchon", why: "Laissez d'abord les deux phases se séparer." },
  { id: "drain", label: "Ouvrir le robinet et recueillir la phase du bas", why: "Retirez le bouchon avant de vidanger, sinon le liquide ne s'écoule pas correctement." },
];
const BUCHNER = [
  { id: "paper", label: "Poser et mouiller le papier filtre" },
  { id: "pumpOn", label: "Ouvrir la trompe à eau", why: "Posez d'abord le papier filtre." },
  { id: "pour", label: "Verser la suspension", why: "Mettez sous vide avant de verser." },
  { id: "rinse", label: "Rincer le solide au solvant froid" },
  { id: "unplug", label: "Débrancher le tuyau à vide", why: "Terminez la filtration avant de débrancher." },
  { id: "pumpOff", label: "Fermer la trompe à eau", why: "Débranchez le tuyau avant de fermer la trompe, sinon l'eau remonte dans la fiole." },
];
const RECRYST = [
  { id: "dissolve", label: "Dissoudre à chaud dans le minimum de solvant", see: "Le solide se dissout dans le solvant bouillant ; les impuretés insolubles restent en suspension." },
  { id: "hotfilter", label: "Filtrer à chaud", why: "Il faut d'abord dissoudre à chaud.", see: "Les impuretés insolubles sont retenues sur le filtre." },
  { id: "cool", label: "Refroidir lentement, puis dans la glace", why: "Filtrez à chaud avant de refroidir.", see: "Les cristaux se forment ; les impuretés solubles restent dans le solvant." },
  { id: "collect", label: "Filtrer sur Büchner et sécher", why: "Attendez la cristallisation.", see: "Cristaux purifiés isolés. Vérifiez leur température de fusion (onglet Caractérisation)." },
];

const flask = (fill, extra = "") => `<svg viewBox="0 0 260 260" class="tp-art" role="img" aria-label="Erlenmeyer">
  <path class="paperfill" d="M105 30v60L45 215q-6 15 12 15h146q18 0 12-15l-60-125V30"/>${fill}${extra}</svg>`;

const STATIONS = {
  reflux: { title: "Chauffage à reflux", stage: "Étape 1 · Réaliser",
    why: "Chauffer accélère la réaction ; le réfrigérant condense les vapeurs pour ne perdre aucune matière. La pierre ponce régularise l'ébullition. H₂SO₄ sert de catalyseur.",
    controls: (s) => check("pumice", "Pierre ponce") + check("catalyst", "Catalyseur H₂SO₄ (concentré : corrosif)") +
      check("topOpen", "Haut du réfrigérant ouvert") + check("water", "Circulation d'eau") + inlet() +
      check("raised", "Support élévateur monté") + button("heat", s.heating ? "Arrêter le chauffage" : "Chauffer", true) +
      '<p class="bench-note">Variante : ballon bicol + ampoule de coulée pour ajouter un réactif pendant le reflux.</p>',
    view: (s) => art.reflux(s),
    status: (s) => s.heating ? `Reflux en cours : les vapeurs se condensent et retombent dans le ballon.${s.catalyst ? " Catalyseur présent." : ""} Vitesse et température non modélisées.` : "Chauffage arrêté." },

  decant: { title: "Extraction liquide-liquide", stage: "Étape 2 · Isoler",
    why: "Un soluté passe d'une phase à l'autre selon sa solubilité. La phase la plus dense est en bas. Bon solvant : non miscible à l'eau, dissout bien le produit, bout bas, inerte.",
    controls: () => select("solvent", "Solvant à mettre avec l'eau", ["ether", "ethyl_acetate", "dcm", "cyclohexane", "ethanol"].map((k) => [k, L[k].name])) + stepButtons(DECANT),
    view: (s) => {
      const [low, high] = phaseOrder(L.water, L[s.solvent]).map((x) => ({
        name: x === L.water ? "Phase aqueuse" : "Phase organique", cls: x === L.water ? "waterfill" : "orgfill" }));
      return art.decanter({ empty: s.done === 0, phases: [low, high], mixed: s.done >= 2 && s.done < 4, stopper: s.done >= 1 && s.done < 5, tap: s.done === 6, drained: s.done === 6 ? 1 : 0 }) + checklist(DECANT, s.done);
    },
    status: (s) => {
      const x = L[s.solvent], [low] = phaseOrder(L.water, x);
      return `Densités : ${x.name} ${fr(x.density)} (${x.density_temp_c} °C), eau ${fr(L.water.density)} (25 °C). En bas : ${low === L.water ? "phase aqueuse" : "phase organique"}.`;
    } },

  buchner: { title: "Filtration sous vide (Büchner)", stage: "Étape 2 · Isoler un solide",
    why: "La dépression dans la fiole à vide sépare vite le solide du liquide. Débrancher le tuyau AVANT de fermer la trompe.",
    controls: () => stepButtons(BUCHNER),
    view: (s) => art.buchner({ pump: s.pump, hose: s.hose, liquid: s.done === 3, solid: s.done >= 3, filtrate: s.done >= 3 }) + checklist(BUCHNER, s.done),
    status: (s) => s.done === BUCHNER.length ? "Solide isolé. Séchage : aspiration, étuve sous le point de fusion, ou dessiccateur." : "Suivez les étapes dans l'ordre." },

  distil: { title: "Distillation", stage: "Étape 3 · Purifier un liquide",
    why: "Le composé le plus volatil passe en premier. La colonne de Vigreux crée des équilibres liquide-vapeur successifs pour séparer des liquides aux Téb proches.",
    controls: (s) => {
      const items = ["ether", "dcm", "ethyl_acetate", "ethanol", "water", "acetic_acid", "cyclohexane"].map((k) => [k, L[k].name]);
      return select("a", "Liquide A", items) + select("b", "Liquide B", items) +
        select("mode", "Montage", [["simple", "distillation simple"], ["fractionnée", "distillation fractionnée"]]) +
        select("fill", "Remplissage du ballon", [[0.5, "1/2"], [0.65, "65 %"], [0.8, "80 %"]]) +
        check("pumice", "Pierre ponce") + check("open", "Sortie ouverte à l'air") + check("water", "Circulation d'eau") + inlet() +
        button("heat", s.heating ? "Arrêter le chauffage" : "Chauffer", true);
    },
    view: (s) => art.distillation(s),
    status: (s) => {
      if (s.a === s.b) return "Choisissez deux liquides différents.";
      const [first, second] = boilingOrder(L[s.a], L[s.b]);
      const base = `Téb des corps purs : ${first.name} ${fr(first.bp_c)} °C, ${second.name} ${fr(second.bp_c)} °C.`;
      if (!s.heating) return base;
      return `${base} Le distillat s'enrichit d'abord en ${first.name}. Température de tête non estimée : le mélange réel n'est pas modélisé et des azéotropes sont possibles. Ne chauffez jamais à sec.`;
    } },

  recryst: { title: "Recristallisation", stage: "Étape 3 · Purifier un solide",
    why: "Le solide et ses impuretés n'ont pas la même solubilité à chaud et à froid.",
    controls: () => stepButtons(RECRYST),
    view: (s) => flask(s.done ? '<path class="mixfill" d="M72 160h116l28 58q4 12-12 12H56q-16 0-12-12z"/>' : "",
      (s.done === 0 ? '<path class="cakefill" d="M75 230q55-40 110 0z"/>' : "") +
      (s.done >= 3 ? [80, 102, 125, 148, 170].map((x, i) => `<path class="crystal" d="M${x} ${206 + (i % 2) * 8}l8 9-8 9-8-9z"/>`).join("") : "")) + checklist(RECRYST, s.done),
    status: (s) => (s.done ? RECRYST[s.done - 1].see : "Solide impur au fond de l'erlenmeyer.") },

  dry: { title: "Séchage d'un liquide (MgSO₄)", stage: "Étape 3 · Purifier",
    why: "Le sel anhydre capte l'eau dissoute : MgSO₄ + 7 H₂O → MgSO₄·7H₂O. On en ajoute jusqu'à ce qu'une partie de la poudre reste libre, puis on filtre.",
    controls: () => button("spatula", "Ajouter une spatule de MgSO₄", true),
    view: (s) => flask('<path class="orgfill" d="M72 160h116l28 58q4 12-12 12H56q-16 0-12-12z"/>',
      Array.from({ length: s.added * 9 }, (_, i) => s.added < 3
        ? `<circle class="stone" cx="${95 + (i % 5) * 7 + (i > 8 ? 42 : 0)}" cy="${222 - Math.floor((i % 9) / 5) * 7}" r="5"/>`
        : `<circle class="powder" cx="${62 + ((i * 37) % 136)}" cy="${190 + ((i * 23) % 36)}" r="2.5"/>`).join("")),
    status: (s) => !s.added ? "Liquide organique humide." : s.added < 3 ? "La poudre s'agglomère : il reste de l'eau. (Illustration, quantité non modélisée.)" : "De la poudre reste libre : le liquide est sec. Filtrez." },

  charac: { title: "Caractérisation", stage: "Étape 4 · Identifier",
    why: "Solide : température de fusion au banc Köfler. Liquide : indice de réfraction au réfractomètre d'Abbe (raie D, 589,3 nm, 20 °C).",
    controls: () => select("solid", "Solide (banc Köfler)", [["benzoic_acid", L.benzoic_acid.name]]) + input("mp", "Votre température de fusion mesurée (°C)") +
      select("liquid", "Liquide (réfractomètre d'Abbe)", ["water", "ethanol", "acetic_acid", "ethyl_acetate", "ether", "dcm", "cyclohexane"].map((k) => [k, L[k].name])) + input("nd", "Votre indice de réfraction mesuré"),
    view: (s) => {
      const row = (name, ref, got, unit, digits) => {
        const n = got.trim() ? Number(got.replace(",", ".")) : NaN;
        return `<tr><td>${name}</td><td>${fr(ref)} ${unit}</td><td>${Number.isFinite(n) ? `${n > ref ? "+" : ""}${fr(n - ref, digits)} ${unit}` : "—"}</td></tr>`;
      };
      const s1 = L[s.solid], s2 = L[s.liquid];
      return `<table class="tp-table"><thead><tr><th>Mesure</th><th>Référence</th><th>Écart</th></tr></thead><tbody>${
        row(`Tfus, ${s1.name}`, s1.mp_c, s.mp, "°C", 1)}${row(`nD, ${s2.name}${s2.n_temp_c ? ` (${s2.n_temp_c} °C)` : " (température non précisée)"}`, s2.n_d, s.nd, "", 4)}</tbody></table>
        <p class="bench-note">Références : PubChem (CID ${s1.cid} et ${s2.cid}). L'écart seul ne prouve pas la pureté.</p>`;
    },
    status: () => "Entrez vos mesures pour les comparer à la référence." },

  tests: { title: "Tests chimiques par fonction", stage: "Étape 4 · Identifier",
    why: "Chaque fonction donne une observation caractéristique avec son réactif.",
    controls: () => select("test", "Fonction à tester", TESTS.map((t, i) => [i, t.name])) + button("pour", "Ajouter le réactif", true),
    view: (s) => {
      const t = TESTS[s.test], color = s.poured ? t.after : t.before;
      return `<svg viewBox="0 0 160 240" class="tp-art tp-tube" role="img" aria-label="Tube à essai"><path fill="${color}" d="M58 110h44v85a22 22 0 0 1-44 0z"/>
        <path class="g" d="M58 25v170a22 22 0 0 0 44 0V25M50 25h60"/>
        ${s.poured && t.solid ? `<path fill="${t.solid}" stroke="#777" d="M60 190q20-14 40 0v5a20 20 0 0 1-40 0z"/>` : ""}
        ${s.poured && t.gas ? [0, 1, 2, 3, 4].map((i) => `<circle class="bubble" style="animation-delay:${i * 0.2}s" cx="${66 + i * 7}" cy="185" r="3"/>`).join("") : ""}</svg>
        ${s.poured ? `<p><b>${t.seen}</b></p><p class="tp-eq">${t.equation}</p>${t.note ? `<p class="bench-note">${t.note}</p>` : ""}` : ""}`;
    },
    status: (s) => `Réactif : ${TESTS[s.test].reagent}.` },

  yield: { title: "Rendement : acétate d'éthyle", stage: "Calculs",
    why: "CH₃COOH + C₂H₅OH ⇌ CH₃COOC₂H₅ + H₂O (H₂SO₄). Réactif limitant : le plus petit n/ν. R = m_exp / m_th × 100.",
    controls: () => input("acidMl", "Acide éthanoïque (mL)") + input("ethanolMl", "Éthanol (mL)") + input("productMl", "Ester obtenu (mL)"),
    view: (s) => {
      try {
        const n = (v) => (String(v).trim() ? Number(String(v).replace(",", ".")) : NaN);
        const r = esterYield({ acidMl: n(s.acidMl), ethanolMl: n(s.ethanolMl), productMl: n(s.productMl) });
        return `<table class="tp-table"><tbody>${[["n acide", `${fr(r.nAcid, 4)} mol`], ["n éthanol", `${fr(r.nEthanol, 4)} mol`], ["Réactif limitant", r.limiting],
          ["Masse théorique", `${fr(r.theoretical, 2)} g`], ["Masse obtenue", `${fr(r.actual, 2)} g`], ["Rendement", `${fr(r.percent, 2)} %`]]
          .map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}</tbody></table>${r.percent > 100 ? '<p class="error">Rendement > 100 % : produit humide ou erreur de mesure.</p>' : ""}
          <p class="bench-note">Constantes du guide de cours : ρ = 1,05 / 0,79 / 0,90 g/mL ; M = 60 / 46 / 88 g/mol.</p>`;
      } catch (err) { return `<p class="error">${err.message}</p>`; }
    },
    status: () => "Calcul en direct." },
};

function draw() {
  const def = STATIONS[station], s = S[station];
  $("tp-tabs").innerHTML = Object.entries(STATIONS).map(([k, d]) =>
    `<button type="button" data-station="${k}" aria-pressed="${k === station}">${d.title}</button>`).join("");
  $("tp-controls").innerHTML = def.controls(s) + button("reset", "Recommencer");
  drawView();
}
function drawView() {
  const def = STATIONS[station], s = S[station];
  $("tp-stage").textContent = def.stage;
  $("tp-title").textContent = def.title;
  $("tp-why").textContent = def.why;
  $("tp-view").innerHTML = def.view(s);
  $("tp-status").textContent = def.status(s);
  $("tp-message").textContent = message?.text || "";
  $("tp-message").className = message ? (message.bad ? "error" : "tp-ok") : "hidden";
}

const PROCEDURES = { decant: DECANT, buchner: BUCHNER, recryst: RECRYST };
function act(name) {
  const s = S[station];
  message = null;
  if (name === "reset") S[station] = fresh[station]();
  else if (name === "spatula") s.added = Math.min(4, s.added + 1);
  else if (name === "pour") s.poured = true;
  else if (name === "heat") {
    if (s.heating) s.heating = false;
    else {
      const problems = station === "reflux" ? refluxProblems(s) : distillationProblems(s);
      if (s.a !== undefined && s.a === s.b) problems.push("Choisissez deux liquides différents.");
      if (problems.length) say(`Chauffage refusé. ${problems.join(" ")}`, true);
      else { s.heating = true; if (station === "distil") s.collected = true; say("Conditions de sécurité vérifiées."); }
    }
  } else if (name.startsWith("step:")) {
    const id = name.slice(5);
    if (station === "decant" && s.solvent === "ethanol") say("L'éthanol est miscible à l'eau : une seule phase, aucune extraction possible. Changez de solvant.", true);
    else try {
      s.done = advance(PROCEDURES[station], s.done, id);
      if (id === "pumpOn") s.pump = true;
      if (id === "unplug") s.hose = false;
      if (id === "pumpOff") s.pump = false;
    } catch (err) {
      say(station === "buchner" && id === "pumpOff" && s.hose && s.pump
        ? BUCHNER.at(-1).why : err.message, true);
    }
  }
  draw();
}

export function initTp() {
  const root = $("tp");
  root.addEventListener("click", (ev) => {
    const tab = ev.target.closest("[data-station]");
    if (tab) { station = tab.dataset.station; message = null; draw(); return; }
    const b = ev.target.closest("[data-act]");
    if (b) act(b.dataset.act);
  });
  const change = (ev) => {
    const el = ev.target.closest("[data-key]");
    if (!el) return;
    const s = S[station], key = el.dataset.key;
    const typing = el.tagName === "INPUT" && el.type !== "checkbox";
    if (typing !== (ev.type === "input")) return;
    s[key] = el.type === "checkbox" ? el.checked : key === "fill" || key === "test" ? Number(el.value) : el.value;
    message = null;
    // Any change to a set-up or choice stops the heat and restarts that procedure.
    if ("heating" in s) { s.heating = false; if (key === "a" || key === "b") s.collected = false; }
    if (key === "solvent") s.done = 0;
    if (key === "test") s.poured = false;
    if (typing) drawView(); else draw();
  };
  root.addEventListener("change", change);
  root.addEventListener("input", change);
  $("sidebar").addEventListener("click", (ev) => {
    const b = ev.target.closest("button");
    if (b) showTp(b.id === "btn-tp");
  });
  draw();
  const link = new URLSearchParams(location.hash.slice(1));
  if (link.get("tool") === "tp") {
    if (STATIONS[link.get("station")]) station = link.get("station");
    showTp(true);
    draw();
  }
}

export function showTp(visible) {
  $("tp").classList.toggle("hidden", !visible);
  document.querySelector("main").classList.toggle("tp-open", visible);
  if (visible) document.querySelectorAll("#sidebar button").forEach((b) => b.classList.toggle("active", b.id === "btn-tp"));
}
