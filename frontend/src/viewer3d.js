/** 3D viewer wrapper around locally-bundled 3Dmol.js (BSD-3-Clause). */
/* 3Dmol is loaded on demand, only once a 3D view is opened. */
let $3Dmol = null;
export async function load3D() {
  if (!$3Dmol) $3Dmol = await import("3dmol");
  return $3Dmol;
}

let viewer = null;
let spinning = false;

export function show3D(container, molblock, energyText) {
  container.innerHTML = "";
  const config = { backgroundColor: "#ffffff" };
  viewer = $3Dmol.createViewer(container, config);
  viewer.addModel(molblock, "mol");
  viewer.setStyle({}, { stick: { radius: 0.15 }, sphere: { scale: 0.25 } });
  viewer.zoomTo();
  viewer.render();
  spinning = false;
  document.getElementById("energy-label").textContent = energyText || "";
  document.getElementById("btn-spin").textContent = "Rotation";
}

export function toggleSpin() {
  if (!viewer) return;
  spinning = !spinning;
  viewer.spin(spinning ? "y" : undefined);
  document.getElementById("btn-spin").textContent = spinning ? "Arrêter" : "Rotation";
}

/** Frame-by-frame animation (used by the torsion-scan animation, P4).
 *  frames: [{molblock, energy}] */
export function playFrames(container, frames, energyElement, intervalMs = 220) {
  if (!frames || !frames.length) return;
  container.innerHTML = "";
  const v = $3Dmol.createViewer(container, { backgroundColor: "#ffffff" });
  let i = 0;
  const renderFrame = () => {
    v.clear();
    v.addModel(frames[i].molblock, "mol");
    v.setStyle({}, { stick: { radius: 0.15 }, sphere: { scale: 0.25 } });
    v.zoomTo();
    v.render();
    if (energyElement) {
      energyElement.textContent =
        `image ${i + 1}/${frames.length} · E = ${frames[i].energy} kcal/mol`;
    }
    i = (i + 1) % frames.length;
  };
  renderFrame();
  return setInterval(renderFrame, intervalMs);
}
