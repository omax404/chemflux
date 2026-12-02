/** Mechanism state machine (pure). A mechanism gives only its first state and the
 *  curly arrows; every later state, charge and broken/formed bond is derived. */
export const VALENCE = { H: 1, C: 4, N: 5, O: 6, Cl: 7, Br: 7, S: 6, P: 5, Mn: 7, Cr: 6, Zn: 2, Ni: 0, Py: 2, R: 1 };
const EN = { H: 2.2, C: 2.55, N: 3.04, O: 3.44, Cl: 3.16, Br: 2.96, S: 2.58, P: 2.19, Mn: 1.55, Cr: 1.66, Zn: 1.65, Ni: 1.91, Py: 3.04, R: 2.55 };
export const key = (a, b) => [a, b].sort().join("-");

function parseBonds(text) {
  const bonds = {};
  for (const item of text.split(/\s+/).filter(Boolean)) {
    const m = item.match(/^(\w+)-(\w+):(\d)([wh]?)$/);
    if (!m) throw new Error(`bad bond ${item}`);
    bonds[key(m[1], m[2])] = { a: m[1], b: m[2], order: Number(m[3]), stereo: m[4] };
  }
  return bonds;
}
export const bondSum = (bonds, id) => Object.values(bonds).reduce((n, b) => n + (b.a === id || b.b === id ? b.order : 0), 0);
const charge = (el, nb, bonds, id) => VALENCE[el] - nb - bondSum(bonds, id);

/** arrow: [source, target, fishhook?]; "lp:X" lone pair, "r:X" radical, "b:X-Y" bond, "a:X" atom */
export function applyArrows(state, arrows, atoms) {
  const bonds = structuredClone(state.bonds), nb = { ...state.nb };
  const touch = (ref, delta) => {
    const [a, b] = ref.split("-");
    if (!atoms[a] || !atoms[b]) throw new Error(`unknown bond ${ref}`);
    const k = key(a, b);
    bonds[k] ||= { a, b, order: 0, stereo: "" };
    bonds[k].order += delta;
  };
  for (const [from, to, fish] of arrows) {
    const electrons = fish ? 1 : 2;
    const [fk, fv] = from.split(":"), [tk, tv] = to.split(":");
    if (fk === "b") {
      if (!state.bonds[key(...fv.split("-"))]) throw new Error(`no bond to take from: ${from}`);
      touch(fv, -electrons / 2);
    } else {
      if (!atoms[fv] || state.nb[fv] < electrons) throw new Error(`no electrons at ${from}`);
      nb[fv] -= electrons;
    }
    if (tk === "b") touch(tv, electrons / 2);
    else {
      if (!atoms[tv]) throw new Error(`unknown atom ${to}`);
      nb[tv] += electrons;
    }
  }
  for (const [k, b] of Object.entries(bonds)) {
    if (!Number.isInteger(b.order) || b.order < 0) throw new Error(`impossible bond order ${b.order} on ${k}`);
    if (!b.order) delete bonds[k];
  }
  return { bonds, nb };
}

export function build(mech) {
  const { atoms } = mech;
  const frames = [];
  let bonds = parseBonds(mech.bonds), nb = {};
  let pos = Object.fromEntries(Object.entries(atoms).map(([id, [, x, y]]) => [id, [x, y]]));
  for (const [id, [el]] of Object.entries(atoms)) nb[id] = VALENCE[el] - (mech.q?.[id] || 0) - bondSum(bonds, id);
  let pending = null;
  mech.states.forEach((s, i) => {
    if (pending) ({ bonds, nb } = pending);
    pos = { ...pos, ...(s.move || {}) };
    const q = Object.fromEntries(Object.entries(atoms).map(([id, [el]]) => [id, charge(el, nb[id], bonds, id)]));
    const drawn = structuredClone(bonds);
    for (const item of s.stereo || []) {
      const [, a, b, mark] = item.match(/^(\w+)-(\w+):([wh])$/);
      if (!drawn[key(a, b)]) throw new Error(`stereo on missing bond ${item}`);
      Object.assign(drawn[key(a, b)], { a, b, stereo: mark });
    }
    const frame = { ...s, bonds: drawn, nb, q, pos, hide: new Set(s.hide || []), arrows: s.arrows || [] };
    frames.push(frame);
    if (i === mech.states.length - 1) return;
    if (s.set) {
      const next = parseBonds(s.set.bonds);
      pending = { bonds: next, nb: Object.fromEntries(Object.entries(atoms).map(([id, [el]]) =>
        [id, VALENCE[el] - (s.set.q?.[id] || 0) - bondSum(next, id)])) };
    } else pending = applyArrows(frame, frame.arrows, atoms);
  });
  return frames;
}

/** Bonds broken and formed between two frames, derived from bond orders. */
export function changes(a, b) {
  const broken = [], formed = [];
  for (const k of new Set([...Object.keys(a.bonds), ...Object.keys(b.bonds)])) {
    const before = a.bonds[k]?.order || 0, after = b.bonds[k]?.order || 0;
    if (before === after) continue;
    const bond = a.bonds[k] || b.bonds[k];
    const kind = Math.max(before, after) > 1 ? "π" : "σ";
    (after < before ? broken : formed).push({ ...bond, kind });
  }
  return { broken, formed };
}

export function describeAtom(mech, frame, id) {
  const el = mech.atoms[id][0];
  const mine = Object.values(frame.bonds).filter((b) => b.a === id || b.b === id);
  let ox = frame.q[id];
  for (const b of mine) ox -= b.order * Math.sign(EN[el] - EN[mech.atoms[b.a === id ? b.b : b.a][0]]);
  const steric = mine.length + Math.floor(frame.nb[id] / 2);
  const hyb = ["C", "N", "O"].includes(el) ? { 2: "sp", 3: "sp²", 4: "sp³" }[steric] || "—" : "—";
  return { element: el, charge: frame.q[id], oxidation: el === "R" || el === "Py" ? null : ox, hybridisation: hyb };
}
