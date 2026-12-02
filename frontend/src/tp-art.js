/** Original SVG line schematics of the four practical set-ups. */
const label = (x, y, text, tx, ty, anchor = "start") =>
  `<path class="lead" d="M${x} ${y}L${anchor === "start" ? tx - 4 : tx + 4} ${ty - 4}"/><text x="${tx}" y="${ty}" text-anchor="${anchor}">${text}</text>`;
const stand = (x) => `<path class="g" d="M${x} 60V462"/><rect class="g" x="${x - 20}" y="462" width="250" height="10"/>`;
const clamp = (x1, x2, y) => `<path class="g" d="M${x1} ${y}H${x2}"/><rect class="solidfill" x="${x1 - 7}" y="${y - 8}" width="14" height="16"/>`;
const bubbles = (on, cx, cy) => (on ? [0, 1, 2, 3, 4].map((i) =>
  `<circle class="bubble" style="animation-delay:${i * 0.23}s" cx="${cx - 24 + i * 12}" cy="${cy}" r="${2 + (i % 2)}"/>`).join("") : "");
const stones = (show, cx, cy) => (show ? [-18, 0, 17].map((d) =>
  `<ellipse class="stone" cx="${cx + d}" cy="${cy}" rx="6" ry="4"/>`).join("") : "");
const svg = (name, body) => `<svg viewBox="0 0 520 490" class="tp-art" role="img" aria-label="${name}">${body}</svg>`;

export function reflux(s) {
  const lift = s.raised ? 0 : 44;
  const inY = s.inlet === "bas" ? 190 : 70, outY = s.inlet === "bas" ? 70 : 190;
  return svg("Montage de chauffage à reflux", `${stand(120)}
    <rect class="${s.water ? "waterfill" : "g"}" x="233" y="50" width="44" height="160" rx="14"/>
    <rect class="paperfill" x="247" y="30" width="16" height="228"/>
    ${s.topOpen ? "" : '<rect class="stopper" x="244" y="20" width="22" height="16"/>'}
    <path class="g" d="M277 ${inY}h20M277 ${outY}h20"/>
    <path class="paperfill" d="M243 252h24v36a52 52 0 1 1-24 0z"/>
    <path class="mixfill" d="M207 346h96a49 49 0 0 1-96 0z"/>
    ${stones(s.pumice, 255, 374)}${bubbles(s.heating, 255, 366)}
    ${clamp(120, 243, 268)}
    <g transform="translate(0 ${lift})"><path class="${s.heating ? "hotfill" : "paperfill"}" d="M190 352h24q41 62 82 0h24v52H190z"/>
    <path class="g" d="M200 406h110M200 436h110M212 408l86 26M298 408l-86 26"/></g>
    ${label(298, outY, "Sortie d'eau", 340, outY + 4)}${label(298, inY, "Entrée d'eau", 340, inY + 4)}
    ${label(277, 130, "Réfrigérant à eau", 340, 134)}${label(300, 320, "Ballon", 360, 308)}
    ${label(290, 360, "Mélange réactionnel", 360, 350)}${label(320, 384 + lift, "Chauffe-ballon", 360, 392)}
    ${label(310, 430, "Support élévateur", 360, 446)}${label(120, 268, "Pince", 80, 240, "end")}`);
}

export function decanter(s) {
  const [low, high] = s.phases;
  const level = 1 - s.drained;
  const mixed = s.mixed;
  return svg("Ampoule à décanter", `${stand(120)}
    <defs><clipPath id="amp"><path d="M232 70h46v26q52 28 42 92l-55 108h-20l-55-108q-10-64 42-92z"/></clipPath></defs>
    <g clip-path="url(#amp)">${s.empty ? "" : mixed ? '<rect class="mixfill" x="180" y="140" width="150" height="160"/>' :
      `<rect class="${high.cls}" x="180" y="${140 + 156 * s.drained}" width="150" height="66"/>
       <rect class="${low.cls}" x="180" y="${206 + 156 * s.drained}" width="150" height="${90 * level}"/>`}</g>
    <path class="g" d="M232 70h46v26q52 28 42 92l-55 108h-20l-55-108q-10-64 42-92zM249 296v70M261 296v70"/>
    ${s.stopper ? '<rect class="stopper" x="236" y="52" width="38" height="20"/>' : ""}
    <rect class="solidfill" x="238" y="314" width="34" height="14"/><path class="g tap" d="M272 321h${s.tap ? 8 : 26}"/>
    ${s.tap && s.drained < 1 ? '<path class="drip" d="M255 366v46"/>' : ""}
    ${clamp(120, 200, 180)}
    <path class="paperfill" d="M232 350v36l-50 76h146l-50-76v-36"/>
    ${s.drained ? `<path class="${low.cls}" d="M${208 - 20 * s.drained} ${462 - 40 * s.drained}L182 462h146l-${26 - 20 * s.drained * 0} -${40 * s.drained}z"/>` : ""}
    ${label(274, 62, s.stopper ? "Bouchon" : "Col ouvert", 350, 62)}
    ${s.empty ? "" : mixed ? label(290, 220, "Mélange agité", 350, 200) : label(290, 170, high.name, 350, 160) + label(280, 240, low.name, 350, 236)}
    ${label(284, 321, s.tap ? "Robinet ouvert" : "Robinet fermé", 350, 310)}${label(306, 440, "Erlenmeyer", 362, 430)}`);
}

export function buchner(s) {
  return svg("Filtration sous vide sur Büchner", `${stand(100)}
    <path class="paperfill" d="M185 70h150v90l-60 44v44h-30v-44l-60-44z"/>
    ${s.liquid ? '<rect class="mixfill" x="188" y="96" width="144" height="56"/>' : ""}
    ${s.solid ? '<path class="cakefill" d="M188 158q36-26 72-18t72 18z"/>' : ""}
    <path class="g" stroke-dasharray="5 3" d="M188 159h144"/>
    <path class="stopper" d="M226 212h68l-9 38h-50z"/>
    <path class="paperfill" d="M230 250v60l-72 134q-8 18 14 18h176q22 0 14-18l-72-134v-60"/>
    ${s.filtrate ? '<path class="waterfill" d="M186 394h148l28 52q6 12-10 12H168q-16 0-10-12z"/>' : ""}
    <path class="g" d="M290 290h34"/>
    ${s.hose ? '<path class="hose" d="M324 290q50 0 78 24h40"/>' : '<path class="hose" d="M352 306q30 6 50 8h40"/>'}
    ${s.pump && s.hose ? '<path class="flow" d="M330 290q44 0 72 24h40"/>' : ""}
    ${clamp(100, 230, 268)}
    ${label(335, 90, "Entonnoir Büchner", 366, 76)}${label(320, 156, "Papier filtre + solide", 366, 140)}
    ${label(290, 228, "Cône en caoutchouc", 366, 222)}${label(340, 430, "Fiole à vide / filtrat", 372, 410)}
    <text x="444" y="332" text-anchor="middle">${s.pump ? "Trompe : marche" : "Trompe : arrêt"}</text>
    <text x="444" y="348" text-anchor="middle">${s.hose ? "tuyau branché" : "tuyau débranché"}</text>`);
}

export function distillation(s) {
  const level = 408 - 96 * s.fill;
  const column = s.mode === "fractionnée"
    ? '<path class="paperfill" d="M168 130v30q-14 12 0 24t0 24q-14 12 0 24t0 24v26h24v-26q14-12 0-24t0-24q14-12 0-24t0-24v-30z"/>'
    : '<rect class="paperfill" x="168" y="130" width="24" height="152"/>';
  return svg(`Montage de distillation ${s.mode}`, `${stand(70)}
    <defs><clipPath id="flask"><circle cx="180" cy="358" r="50"/></clipPath></defs>
    <circle class="paperfill" cx="180" cy="358" r="50"/>
    <rect class="mixfill" x="128" y="${level}" width="104" height="${410 - level}" clip-path="url(#flask)"/>
    <rect class="paperfill" x="169" y="280" width="22" height="30"/>${column}
    <path class="paperfill" d="M169 130V96h22v34z"/>
    <path class="g" d="M180 44v82"/><circle class="hotdot" cx="180" cy="128" r="4"/>
    <g transform="rotate(27 192 118)"><rect class="${s.water ? "waterfill" : "g"}" x="222" y="101" width="150" height="34" rx="12"/>
    <rect class="paperfill" x="192" y="111" width="212" height="14"/><path class="g" d="M240 101v-14M354 135v14"/></g>
    <path class="g" d="M352 192q36 14 36 52v62"/>
    ${s.open ? "" : '<rect class="stopper" x="372" y="318" width="32" height="14"/>'}
    ${s.heating ? '<circle class="drop" cx="388" cy="290" r="4"/>' : ""}
    <path class="paperfill" d="M374 330v34l-38 84h104l-38-84v-34"/>
    ${s.collected ? '<path class="waterfill" d="M351 416h74l15 32H336z"/>' : ""}
    ${stones(s.pumice, 180, 394)}${bubbles(s.heating, 180, 384)}
    <path class="${s.heating ? "hotfill" : "paperfill"}" d="M110 374h20q50 72 100 0h20v70H110z"/>
    ${clamp(70, 168, 214)}
    ${label(183, 56, "Thermomètre", 222, 40)}${label(330, 150, "Réfrigérant à eau", 366, 118)}
    <text x="${s.inlet === "bas" ? 306 : 252}" y="${s.inlet === "bas" ? 222 : 82}" text-anchor="middle">entrée d'eau ↓</text>
    ${label(192, 220, s.mode === "fractionnée" ? "Colonne de Vigreux" : "Tête de distillation", 230, 252)}
    ${label(226, 340, "Ballon à fond rond", 262, 326)}${label(250, 412, "Chauffe-ballon", 268, 396)}
    <text x="388" y="476" text-anchor="middle">Erlenmeyer récepteur</text>`);
}
