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
// inside, the outline, and a glow around it. The glow is part of the picture, so it costs the page nothing.
const RECOLOURED = {
  bloodmoon: {
    from: "spatial",
    w: { light: "#fffaf2", dark: "#e0d2d5", line: "#2a1220", edge: "#1a0a14" },
    b: { light: "#3d0d1c", dark: "#0e050b", line: "#e8465a", edge: "#12060d", glow: "#ff2c47" },
  },
  rosewindow: {
    from: "fantasy",
    w: { light: "#fffdf2", dark: "#efcf93", line: "#3a1410", edge: "#1d0709" },
    b: { light: "#271026", dark: "#10050d", line: "#eeb052", edge: "#140509" },
  },
  velvet: {
    from: "celtic",
    w: { light: "#fffdf8", dark: "#e6cdbb", line: "#5a1420", edge: "#3a0912" },
    b: { light: "#31121a", dark: "#120407", line: "#d9a27f", edge: "#0d0204" },
  },
  neonsign: {
    from: "spatial",
    w: { light: "#ffffff", dark: "#b5f1ff", line: "#08306a", edge: "#08255e", glow: "#39d7ff" },
    b: { light: "#0c1546", dark: "#050921", line: "#8fd0ff", edge: "#7fb9ff", glow: "#2a6bff" },
  },
  voltage: {
    from: "chessnut",
    w: { fill: "#ffffff", ink: "#0a1a7a" },
    b: { fill: "#63f3ff", ink: "#050c4a" },
  },
  plasma: {
    from: "celtic",
    w: { light: "#ffffff", dark: "#a9ecff", line: "#123a9c", edge: "#0a2273", glow: "#9af0ff" },
    b: { light: "#26148c", dark: "#08042e", line: "#58e6ff", edge: "#050220", glow: "#3fd8ff" },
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
  const ring = (width, color, opacity = 1) =>
    `<path${shape} fill="none" stroke="${color}" stroke-width="${width}" stroke-linejoin="round" opacity="${opacity}"/>`;
  const glow = c.glow ? ring(110, c.glow, 0.12) + ring(82, c.glow, 0.18) + ring(58, c.glow, 0.35) : "";
  svg = svg.replace(outline, glow + ring(c.glow ? 46 : 35, c.edge));
  return c.glow ? svg.replace(/viewBox="0 0 (\d+)[^"]*"/, 'viewBox="-28 -28 990 990"') : svg;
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
