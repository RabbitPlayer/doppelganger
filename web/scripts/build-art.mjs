// Draws the pictures behind the themes: public/themes/{theme}.svg (used in src/app/themes.css). All our own drawings.
// Run from web/ after a change: npm run art

import { mkdirSync, writeFileSync } from "node:fs";
import { gzipSync } from "node:zlib";

const TO = "public/themes";

/** The same "random" numbers every time, so a new run gives the same picture. */
function dice(seed) {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
}
const r1 = (n) => Math.round(n * 10) / 10;
const at = (cx, cy, radius, angle) => [cx + radius * Math.cos(angle), cy + radius * Math.sin(angle)];
const TURN = 2 * Math.PI;

/** A red moon with a dark bite of shadow, and its double, broken into strips on the water. */
function bloodmoon() {
  const random = dice(7);
  const strips = [];
  for (let i = 0; i < 17; i++) {
    const y = 452 + i * i * 0.62 + i * 7;
    const half = 150 * Math.sqrt(Math.max(0, 1 - ((y - 452) / 330) ** 2)) * (0.55 + random() * 0.5);
    const x = 400 + (random() - 0.5) * 40;
    strips.push(`<rect x="${r1(x - half)}" y="${r1(y)}" width="${r1(2 * half)}" height="${r1(3 + i * 0.5)}" rx="3" opacity="${r1(0.62 - i * 0.03)}"/>`);
  }
  const craters = Array.from({ length: 14 }, () => {
    const [x, y] = at(400, 240, 105 * Math.sqrt(random()), random() * TURN);
    return `<circle cx="${r1(x)}" cy="${r1(y)}" r="${r1(22 + random() * 48)}"/>`;
  });
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800"><defs>
<radialGradient id="halo"><stop offset=".3" stop-color="#d3203d" stop-opacity=".42"/><stop offset="1" stop-color="#d3203d" stop-opacity="0"/></radialGradient>
<radialGradient id="moon" cx=".36" cy=".34" r=".78"><stop stop-color="#e0475a"/><stop offset=".5" stop-color="#a5152f"/><stop offset="1" stop-color="#3a0819"/></radialGradient>
<radialGradient id="sea"><stop stop-color="#4d0a1c"/><stop offset=".55" stop-color="#4d0a1c" stop-opacity=".7"/><stop offset="1" stop-color="#4d0a1c" stop-opacity="0"/></radialGradient></defs><circle cx="400" cy="240" r="380" fill="url(#halo)"/><circle cx="400" cy="240" r="165" fill="url(#moon)"/>
<g fill="url(#sea)" opacity=".5">${craters.join("")}</g><g fill="#a5152f">${strips.join("")}</g></svg>`;
}

/** A rose window: rings of lancets and roundels in coloured glass between lead lines. */
function rosewindow() {
  const glass = ["#a3172f", "#d98a2b", "#6b1240", "#22408c", "#c22a3c", "#f0b44c"];
  const c = 500;
  const parts = [];
  const petal = (n, i, inner, outer, wide) => {
    const a = (i / n) * TURN;
    const [x0, y0] = at(c, c, inner, a);
    const [x1, y1] = at(c, c, outer, a);
    const [lx, ly] = at(c, c, inner + (outer - inner) * 0.68, a - wide);
    const [rx, ry] = at(c, c, inner + (outer - inner) * 0.68, a + wide);
    return `M${r1(x0)} ${r1(y0)}Q${r1(lx)} ${r1(ly)} ${r1(x1)} ${r1(y1)}Q${r1(rx)} ${r1(ry)} ${r1(x0)} ${r1(y0)}Z`;
  };
  for (let i = 0; i < 24; i++) {
    const [x, y] = at(c, c, 438, ((i + 0.5) / 24) * TURN);
    parts.push(`<circle cx="${r1(x)}" cy="${r1(y)}" r="40" fill="${glass[(i * 2) % 6]}"/><circle cx="${r1(x)}" cy="${r1(y)}" r="17" fill="${glass[(i * 2 + 5) % 6]}"/>`);
  }
  for (let i = 0; i < 24; i++) parts.push(`<path d="${petal(24, i, 215, 392, 0.135)}" fill="${glass[[0, 3, 4, 2][i % 4]]}"/>`);
  for (let i = 0; i < 12; i++) {
    const [x, y] = at(c, c, 330, ((i + 0.25) / 12) * TURN);
    parts.push(`<circle cx="${r1(x)}" cy="${r1(y)}" r="13" fill="${glass[5]}"/>`);
  }
  for (let i = 0; i < 12; i++) parts.push(`<path d="${petal(12, i, 62, 205, 0.3)}" fill="${glass[[1, 0][i % 2]]}"/>`);
  parts.push(`<circle cx="${c}" cy="${c}" r="58" fill="${glass[5]}"/><path d="M500 452v96M452 500h96" stroke-width="14"/>`);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000"><defs><radialGradient id="light">
<stop offset=".2" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity=".35"/></radialGradient><mask id="m"><rect width="1000" height="1000" fill="url(#light)"/></mask></defs>
<g mask="url(#m)" opacity=".5" stroke="#12040a" stroke-width="7"><circle cx="500" cy="500" r="486" fill="#2c0d16"/>${parts.join("")}<circle cx="500" cy="500" r="486" fill="none" stroke-width="14"/></g></svg>`;
}

/** Folds of a heavy curtain, lit from above. */
function velvet() {
  const random = dice(21);
  const folds = [];
  for (let x = 0; x < 1600; ) {
    const w = 60 + random() * 90;
    folds.push(`<rect x="${r1(x)}" width="${r1(w + 1)}" height="640" fill="url(#f)"/>`);
    x += w;
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 640" preserveAspectRatio="none"><defs><linearGradient id="f">
<stop stop-color="#2e020b" stop-opacity=".62"/><stop offset=".38" stop-color="#8e0f28" stop-opacity=".5"/><stop offset=".56" stop-color="#b3203c" stop-opacity=".4"/><stop offset="1" stop-color="#2e020b" stop-opacity=".62"/></linearGradient>
<linearGradient id="d" x2="0" y2="1"><stop offset=".35" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient><mask id="m"><rect width="1600" height="640" fill="url(#d)"/></mask></defs>
<g mask="url(#m)">${folds.join("")}</g></svg>`;
}

/** Two neon pawns on the wall, the second one upside down: you and your twin. The halo is drawn, not filtered. */
function neonsign() {
  const pawn = "M300 330h-150c0-45 40-50 46-100h-26c-12 0-12-22 0-22h22c-42-40-22-108 33-108s75 68 33 108h22c12 0 12 22 0 22h-26c6 50 46 55 46 100Z";
  const tube = (color, core, on) =>
    [[46, color, 0.05], [30, color, 0.08], [17, color, 0.16], [8, color, 0.9], [3, core, 1]]
      .map(([w, stroke, o]) => `<path d="${pawn}" stroke="${stroke}" stroke-width="${w}" opacity="${r1(o * on * 100) / 100}"/>`)
      .join("");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 450 700"><defs><radialGradient id="wall"><stop stop-color="#2a6bff" stop-opacity=".38"/><stop offset="1" stop-color="#2a6bff" stop-opacity="0"/></radialGradient></defs>
<circle cx="225" cy="225" r="225" fill="url(#wall)"/><g fill="none" stroke-linejoin="round" stroke-linecap="round">${tube("#28d3ff", "#f2fdff", 1)}<g transform="matrix(1 0 0 -1 0 690)">${tube("#2f6bff", "#9cc0ff", 0.5)}</g></g></svg>`;
}

/** Two huge lightning bolts. */
function voltage() {
  const bolt = "M620 -20 330 330h150L300 700l420-450H550L760 -20Z";
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 760"><path d="${bolt}" transform="translate(150 -10)" fill="#2c50ff"/>
<path d="${bolt}" transform="translate(60 10) scale(.9)" fill="#0a28dc" opacity=".75"/><path d="${bolt}" transform="translate(150 -10)" fill="none" stroke="#6af4ff" stroke-width="5" opacity=".5"/></svg>`;
}

/** A plasma globe: threads of light that wander out from the middle and split. */
function plasma() {
  const random = dice(12);
  const threads = [];
  const grow = (x, y, angle, length, width) => {
    const points = [[x, y]];
    for (let walked = 0; walked < length; walked += 16) {
      angle += (random() - 0.5) * 0.62;
      [x, y] = at(x, y, 16, angle);
      points.push([x, y]);
      if (width > 1.2 && random() < 0.09) grow(x, y, angle + (random() < 0.5 ? -0.6 : 0.6), (length - walked) * 0.6, width * 0.55);
    }
    threads.push([`M${points.map(([a, b]) => `${r1(a)} ${r1(b)}`).join("L")}`, width]);
  };
  for (let i = 0; i < 13; i++) {
    const angle = ((i + random() * 0.6) / 13) * TURN;
    grow(...at(500, 500, 40, angle), angle, 400, 2.6);
  }
  const layer = (grow_, color, opacity) =>
    `<g stroke="${color}" opacity="${opacity}">${threads.map(([d, w]) => `<path d="${d}" stroke-width="${r1(w * grow_)}"/>`).join("")}</g>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000"><defs><radialGradient id="core"><stop stop-color="#dffaff"/><stop offset=".12" stop-color="#58b6ff" stop-opacity=".9"/><stop offset=".4" stop-color="#4a3bff" stop-opacity=".45"/><stop offset="1" stop-color="#4a3bff" stop-opacity="0"/></radialGradient>
<radialGradient id="fade"><stop offset=".3" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient><mask id="m"><circle cx="500" cy="500" r="490" fill="url(#fade)"/></mask></defs>
<circle cx="500" cy="500" r="430" fill="url(#core)"/><g mask="url(#m)" fill="none" stroke-linejoin="round" stroke-linecap="round">${layer(7, "#3b5bff", 0.22)}${layer(2.6, "#58c8ff", 0.4)}${layer(0.8, "#e6fbff", 0.85)}</g></svg>`;
}

mkdirSync(TO, { recursive: true });
for (const draw of [bloodmoon, rosewindow, velvet, neonsign, voltage, plasma]) {
  const svg = draw().replace(/>\n</g, "><") + "\n";
  writeFileSync(`${TO}/${draw.name}.svg`, svg);
  console.log(`${draw.name}: ${(gzipSync(svg).length / 1024).toFixed(1)} KB to download`);
}
