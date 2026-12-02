import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { build, changes, describeAtom } from "./src/mech-logic.js";

const all = JSON.parse(readFileSync(new URL("../data/mechanisms.json", import.meta.url), "utf-8"));
const octet = ["C", "N", "O", "Cl", "Br"];

for (const mech of all) {
  test(`electron bookkeeping: ${mech.id}`, () => {
    assert.ok(mech.source && mech.reflex);
    const frames = build(mech);
    const total = (f) => Object.values(f.q).reduce((a, b) => a + b, 0);
    frames.forEach((f, i) => {
      for (const [id, [el]] of Object.entries(mech.atoms)) {
        const shell = f.nb[id] + 2 * Object.values(f.bonds).reduce((n, b) => n + (b.a === id || b.b === id ? b.order : 0), 0);
        assert.ok(f.nb[id] >= 0, `${mech.id} frame ${i} ${id}: negative electrons ${f.nb[id]}`);
        if (octet.includes(el)) assert.ok(shell <= 8, `${mech.id} frame ${i} ${id}: ${shell} electrons`);
        if (el === "H") assert.ok(shell <= 2, `${mech.id} frame ${i} ${id}: H has ${shell}`);
        // schematic steps do not track metals or by-products
        if (octet.includes(el) && !mech.states.some((s) => s.set)) assert.ok(Math.abs(f.q[id]) <= 1, `${mech.id} frame ${i} ${id}: charge ${f.q[id]}`);
      }
      if (i && !mech.states[i - 1].set) assert.equal(total(f), total(frames[i - 1]), `${mech.id} charge not conserved at ${i}`);
      for (const [from] of f.arrows) assert.ok(from);
    });
  });
}

test("Markovnikov: H on CH2, Br on the middle carbon", () => {
  const f = build(all.find((m) => m.id === "hbr_markovnikov"));
  assert.ok(f.at(-1).bonds["C1-Hx"] && f.at(-1).bonds["Br-C2"]);
  assert.equal(f[1].q.C2, 1);
  assert.equal(changes(f[0], f[1]).formed.length, 1);
});
test("Kharasch: Br ends on the terminal carbon", () => {
  const f = build(all.find((m) => m.id === "hbr_peroxide"));
  assert.ok(f.at(-1).bonds["Br-C1"] && f.at(-1).bonds["C2-Hy"]);
});
test("atom description", () => {
  const m = all.find((x) => x.id === "hbr_markovnikov"), f = build(m);
  assert.equal(describeAtom(m, f[1], "C2").hybridisation, "sp²");
  assert.equal(describeAtom(m, f[0], "Br").oxidation, -1);
});
