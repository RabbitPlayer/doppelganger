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

/** Two huge lightning bolts. */
function voltage() {
  const bolt = "M620 -20 330 330h150L300 700l420-450H550L760 -20Z";
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 760"><path d="${bolt}" transform="translate(150 -10)" fill="#2c50ff"/>
<path d="${bolt}" transform="translate(60 10) scale(.9)" fill="#0a28dc" opacity=".75"/><path d="${bolt}" transform="translate(150 -10)" fill="none" stroke="#6af4ff" stroke-width="5" opacity=".5"/></svg>`;
}

mkdirSync(TO, { recursive: true });
for (const draw of [velvet, voltage]) {
  const svg = draw().replace(/>\n</g, "><") + "\n";
  writeFileSync(`${TO}/${draw.name}.svg`, svg);
  console.log(`${draw.name}: ${(gzipSync(svg).length / 1024).toFixed(1)} KB to download`);
}
