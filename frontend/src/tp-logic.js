/** Pure rules for the organic-chemistry practical bench (no DOM). */

/** Reasons that forbid heating. Empty list = heating allowed. */
export function refluxProblems({ pumice, inlet, water, topOpen, raised }) {
  const p = [];
  if (!topOpen) p.push("Montage fermé : risque d'explosion par surpression. Laissez le haut du réfrigérant ouvert.");
  if (!pumice) p.push("Ajoutez la pierre ponce avant de chauffer (ébullition brutale).");
  if (!water) p.push("Ouvrez la circulation d'eau : les vapeurs ne seraient pas condensées.");
  if (inlet !== "bas") p.push("L'eau doit entrer par le bas pour remplir tout le réfrigérant.");
  if (!raised) p.push("Montez le support élévateur : le chauffe-ballon ne touche pas le ballon.");
  return p;
}

export function distillationProblems({ pumice, inlet, water, open, fill }) {
  const p = [];
  if (!open) p.push("Ne jamais distiller en vase clos.");
  if (!pumice) p.push("Ne jamais distiller sans pierre ponce.");
  if (fill > 2 / 3 + 1e-9) p.push("Ballon rempli à plus des 2/3 : risque de projection dans le récepteur.");
  if (!water) p.push("Ouvrez l'eau du réfrigérant.");
  if (inlet !== "bas") p.push("L'eau doit entrer par le bas du réfrigérant.");
  return p;
}

/** [lower phase, upper phase]: the denser liquid is at the bottom. */
export const phaseOrder = (a, b) => (Number(a.density) > Number(b.density) ? [a, b] : [b, a]);

/** Distillation order: the lower boiling point comes over first. */
export const boilingOrder = (a, b) => [a, b].sort((x, y) => Number(x.bp_c) - Number(y.bp_c));

/** Ordered procedure: returns the new step index, or throws the reason. */
export function advance(steps, done, id) {
  if (steps[done]?.id === id) return done + 1;
  const wanted = steps.findIndex((s) => s.id === id);
  if (wanted < done) throw new Error("Étape déjà faite.");
  throw new Error(steps[done]?.why || `Faites d'abord : ${steps[done]?.label}.`);
}

/** Esterification 1:1 with the constants of the course guide. */
export function esterYield({ acidMl, ethanolMl, productMl }) {
  if (![acidMl, ethanolMl].every((v) => Number.isFinite(v) && v > 0) ||
      !Number.isFinite(productMl) || productMl < 0) throw new Error("Entrez des volumes positifs.");
  const nAcid = (1.05 * acidMl) / 60;
  const nEthanol = (0.79 * ethanolMl) / 46;
  const limiting = nAcid < nEthanol ? "Acide éthanoïque" : "Éthanol";
  const theoretical = Math.min(nAcid, nEthanol) * 88;
  const actual = 0.9 * productMl;
  return { nAcid, nEthanol, limiting, theoretical, actual, percent: (100 * actual) / theoretical };
}
