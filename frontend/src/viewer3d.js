/** 3D viewer wrapper around locally-bundled 3Dmol.js (BSD-3-Clause) with Gasteiger ESP surface (v3.0.0). */
let $3Dmol = null;
export async function load3D() {
  if (!$3Dmol) $3Dmol = await import("3dmol");
  return $3Dmol;
}

let viewer = null;
let spinning = false;
let espActive = false;
let currentCharges = [];

function _chargeToHex(q) {
  const clamped = Math.max(-0.5, Math.min(0.5, q || 0));
  const t = Math.abs(clamped) / 0.5;
  if (clamped < 0) {
    // Negative charge (δ⁻): white -> crimson red
    const gb = Math.round(255 * (1 - 0.82 * t));
    return (0xff << 16) | (gb << 8) | gb;
  }
  // Positive charge (δ⁺): white -> cobalt blue
  const rg = Math.round(255 * (1 - 0.82 * t));
  return (rg << 16) | (rg << 8) | 0xff;
}

export function show3D(container, molblock, energyText, partialCharges = []) {
  container.innerHTML = "";
  const config = { backgroundColor: "#ffffff" };
  viewer = $3Dmol.createViewer(container, config);
  const model = viewer.addModel(molblock, "mol");
  currentCharges = partialCharges || [];
  if (currentCharges.length) {
    const atoms = model.selectedAtoms({});
    atoms.forEach((a, i) => {
      a.properties = a.properties || {};
      a.properties.charge = currentCharges[i]?.q ?? 0;
    });
  }
  viewer.setStyle({}, { stick: { radius: 0.15 }, sphere: { scale: 0.25 } });
  viewer.zoomTo();
  viewer.render();
  spinning = false;
  espActive = false;
  const espBtn = document.getElementById("btn-esp");
  if (espBtn) espBtn.textContent = "Surface ESP";
  document.getElementById("energy-label").textContent = energyText || "";
  document.getElementById("btn-spin").textContent = "Rotation";
}

export function toggleSpin() {
  if (!viewer) return;
  spinning = !spinning;
  viewer.spin(spinning ? "y" : undefined);
  document.getElementById("btn-spin").textContent = spinning ? "Arrêter" : "Rotation";
}

export function toggleESP() {
  if (!viewer) return;
  espActive = !espActive;
  viewer.removeAllSurfaces();
  if (espActive) {
    viewer.addSurface(
      $3Dmol.SurfaceType.VDW,
      {
        opacity: 0.72,
        colorfunc: (atom) => _chargeToHex(atom?.properties?.charge ?? 0),
      },
      {},
    );
  }
  viewer.render();
  const espBtn = document.getElementById("btn-esp");
  if (espBtn) espBtn.textContent = espActive ? "Masquer ESP" : "Surface ESP";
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
