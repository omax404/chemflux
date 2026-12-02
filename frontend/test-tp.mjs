import { test } from "node:test";
import assert from "node:assert/strict";
import * as t from "./src/tp-logic.js";

const safe = { pumice: true, inlet: "bas", water: true, topOpen: true, raised: true, open: true, fill: 0.5 };

test("safe set-ups can be heated", () => {
  assert.deepEqual(t.refluxProblems(safe), []);
  assert.deepEqual(t.distillationProblems(safe), []);
});
test("each unsafe reflux choice blocks heating", () => {
  for (const bad of [{ pumice: false }, { water: false }, { inlet: "haut" }, { topOpen: false }, { raised: false }])
    assert.equal(t.refluxProblems({ ...safe, ...bad }).length, 1);
});
test("three distillation prohibitions", () => {
  for (const bad of [{ open: false }, { pumice: false }, { fill: 0.8 }])
    assert.equal(t.distillationProblems({ ...safe, ...bad }).length, 1);
});
test("density and boiling order", () => {
  const water = { density: "0.995", bp_c: "99.974" }, dcm = { density: "1.3255", bp_c: "39.75" };
  assert.equal(t.phaseOrder(water, dcm)[0], dcm);
  assert.equal(t.boilingOrder(water, dcm)[0], dcm);
});
test("steps must follow the order", () => {
  const steps = [{ id: "a", label: "A" }, { id: "b", label: "B" }];
  assert.equal(t.advance(steps, 0, "a"), 1);
  assert.throws(() => t.advance(steps, 0, "b"));
});
test("yield matches the course worked example", () => {
  const r = t.esterYield({ acidMl: 20, ethanolMl: 10, productMl: 7.5 });
  assert.equal(r.limiting, "Éthanol");
  assert.ok(Math.abs(r.percent - 44.67) < 0.05);
});
