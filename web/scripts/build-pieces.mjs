// Makes one picture file per piece set: public/pieces/{set}.svg, a 6 x 2 grid (white on top: K Q R B N P).
// The site then loads a single small file, and only for the set you chose (see src/app/looks.css).
// Originals: assets/pieces/{set}/wK.svg ... bP.svg; authors and licences: public/pieces/LICENSES.txt.
// Run from web/ after adding or changing a set: npm run pieces

import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { gzipSync } from "node:zlib";

const FROM = "assets/pieces";
const TO = "public/pieces";
const CELL = 100;

// The themes' own pieces: a free set in other colours. For each side: the body from its light to its dark end, the lines
// inside, and the outline.
const RECOLOURED = {
  velvet: {
    from: "celtic",
    w: { light: "#fffdf8", dark: "#e6cdbb", line: "#5a1420", edge: "#3a0912" },
    b: { light: "#31121a", dark: "#120407", line: "#d9a27f", edge: "#0d0204" },
  },
  voltage: {
    from: "chessnut",
    w: { fill: "#ffffff", ink: "#0a1a7a" },
    b: { fill: "#63f3ff", ink: "#050c4a" },
  },
};

function recolour(svg, side, c) {
  if (c.fill) {
    // Chestnut: one shape in the basic colour with lines or fills in the other
    return svg.replace(/#fff\b|#f2f2f2/g, c.fill).replace(/#000\b/g, c.ink).replace(/<svg /, `<svg fill="${c.ink}" `);
  }
  const [light, dark] = side === "w" ? [/stop-color([:=]"?)(?:#fff\b|white)/g, /#bfd3d7/g] : [/stop-color([:=]"?)#7f899b/g, /#1c1c2f/g];
  svg = svg
    .replace(light, (_, sign) => `stop-color${sign}${c.light}`)
    .replace(dark, c.dark)
    .replace(/fill:#fff\b/g, `fill:${c.line}`)
    .replace(/fill:#7f899b/g, `fill:${c.line}`)
    .replace(/stroke:#000/g, `stroke:${c.line}`);
  const outline = svg.match(/<path id="boundary"[^>]*>/)[0];
  const shape = outline.match(/ d="[^"]+"/)[0];
  return svg.replace(outline, `<path${shape} fill="none" stroke="${c.edge}" stroke-width="35" stroke-linejoin="round"/>`);
}

/** One piece as a nested <svg>. Its ids and class names get a prefix: the same names are used in every piece. */
function cell(source, prefix, x, y) {
  let svg = source.replace(/<\?xml[^>]*\?>|<!--[\s\S]*?-->|<metadata[\s\S]*?<\/metadata>/g, "").trim();
  const viewBox = svg.match(/viewBox="([^"]+)"/)?.[1];
  if (!viewBox) throw new Error(`${prefix}: no viewBox`);
  if (/<script|<image|<foreignObject|\son\w+=|href="(?!#)/i.test(svg)) throw new Error(`${prefix}: not a plain drawing`);
  const open = svg.match(/^<svg[^>]*>/)[0];
  const style = open.match(/style="([^"]+)"/)?.[1].replace("color-scheme:light only", "") ?? "";
  const fill = open.match(/ fill="[^"]+"/)?.[0] ?? "";
  svg = svg
    .slice(open.length, svg.lastIndexOf("</svg>"))
    .replace(/\bid="([^"]+)"/g, `id="${prefix}-$1"`)
    .replace(/url\((['"]?)#([^)'"]+)\1\)/g, `url(#${prefix}-$2)`)
    .replace(/href="#([^"]+)"/g, `href="#${prefix}-$1"`)
    .replace(/class="([^"]+)"/g, (_, names) => `class="${names.trim().split(/\s+/).map((n) => `${prefix}-${n}`).join(" ")}"`)
    .replace(/(<style[^>]*>)([\s\S]*?)(<\/style>)/g, (_, a, css, b) => a + css.replace(/\.([A-Za-z][\w-]*)/g, `.${prefix}-$1`) + b);
  return `<svg x="${x}" y="${y}" width="${CELL}" height="${CELL}" viewBox="${viewBox}"${fill}${style ? ` style="${style}"` : ""}>${svg}</svg>`;
}

mkdirSync(TO, { recursive: true });
const sets = [...readdirSync(FROM).map((set) => [set, { from: set }]), ...Object.entries(RECOLOURED)];
for (const [set, colours] of sets) {
  const original = (side, piece) => readFileSync(join(FROM, colours.from, `${side}${piece}.svg`), "utf8");
  const cells = [..."wb"].flatMap((side, row) =>
    [..."KQRBNP"].map((piece, column) =>
      cell(
        colours[side] ? recolour(original(side, piece), side, colours[side]) : original(side, piece),
        `${side}${piece}`,
        column * CELL,
        row * CELL,
      ),
    ),
  );
  const sheet =
    `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" ` +
    `viewBox="0 0 ${6 * CELL} ${2 * CELL}">${cells.join("")}</svg>\n`;
  writeFileSync(join(TO, `${set}.svg`), sheet);
  console.log(`${set}: ${(sheet.length / 1024).toFixed(0)} KB, ${(gzipSync(sheet).length / 1024).toFixed(0)} KB to download`);
}
