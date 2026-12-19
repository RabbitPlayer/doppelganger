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

/** One piece as a nested <svg>. Its ids and class names get a prefix: the same names are used in every piece. */
function cell(source, prefix, x, y) {
  let svg = source.replace(/<\?xml[^>]*\?>|<!--[\s\S]*?-->|<metadata[\s\S]*?<\/metadata>/g, "").trim();
  const viewBox = svg.match(/viewBox="([^"]+)"/)?.[1];
  if (!viewBox) throw new Error(`${prefix}: no viewBox`);
  if (/<script|<image|<foreignObject|\son\w+=|href="(?!#)/i.test(svg)) throw new Error(`${prefix}: not a plain drawing`);
  const open = svg.match(/^<svg[^>]*>/)[0];
  const style = open.match(/style="([^"]+)"/)?.[1].replace("color-scheme:light only", "") ?? "";
  svg = svg
    .slice(open.length, svg.lastIndexOf("</svg>"))
    .replace(/\bid="([^"]+)"/g, `id="${prefix}-$1"`)
    .replace(/url\((['"]?)#([^)'"]+)\1\)/g, `url(#${prefix}-$2)`)
    .replace(/href="#([^"]+)"/g, `href="#${prefix}-$1"`)
    .replace(/class="([^"]+)"/g, (_, names) => `class="${names.trim().split(/\s+/).map((n) => `${prefix}-${n}`).join(" ")}"`)
    .replace(/(<style[^>]*>)([\s\S]*?)(<\/style>)/g, (_, a, css, b) => a + css.replace(/\.([A-Za-z][\w-]*)/g, `.${prefix}-$1`) + b);
  return `<svg x="${x}" y="${y}" width="${CELL}" height="${CELL}" viewBox="${viewBox}"${style ? ` style="${style}"` : ""}>${svg}</svg>`;
}

mkdirSync(TO, { recursive: true });
for (const set of readdirSync(FROM)) {
  const cells = [..."wb"].flatMap((side, row) =>
    [..."KQRBNP"].map((piece, column) =>
      cell(readFileSync(join(FROM, set, `${side}${piece}.svg`), "utf8"), `${side}${piece}`, column * CELL, row * CELL),
    ),
  );
  const sheet =
    `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" ` +
    `viewBox="0 0 ${6 * CELL} ${2 * CELL}">${cells.join("")}</svg>\n`;
  writeFileSync(join(TO, `${set}.svg`), sheet);
  console.log(`${set}: ${(sheet.length / 1024).toFixed(0)} KB, ${(gzipSync(sheet).length / 1024).toFixed(0)} KB to download`);
}
