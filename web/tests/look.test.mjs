// Run from web/: node --test tests/   The look (theme, board colours, piece set) and how the browser remembers it.
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { beforeEach, test } from "node:test";

let saved; // what the browser remembers
let page; // the data-* attributes of <html>
let lessMotion; // "reduced motion" in the computer's settings

beforeEach(() => {
  saved = {};
  page = {};
  lessMotion = false;
  globalThis.matchMedia = () => ({ matches: lessMotion });
  globalThis.localStorage = {
    getItem: (key) => saved[key] ?? null,
    setItem: (key, value) => {
      saved[key] = value;
    },
  };
  globalThis.document = { documentElement: { dataset: page } };
});

let fresh = 0;
const load = () => import(`../src/lib/look.ts?${fresh++}`); // a new copy each time, like loading the page again

const CSS = readFileSync("src/app/looks.css", "utf8") + readFileSync("src/app/themes.css", "utf8");

test("a first visit gets the site's own look", async () => {
  const { getLook, shown } = await load();
  assert.deepEqual(getLook(), { theme: "classic", board: null, pieces: null, effects: null });
  assert.deepEqual(shown(getLook()), { theme: "classic", board: "mist", pieces: "classic" });
});

test("a choice is shown at once and remembered on the next visit", async () => {
  const first = await load();
  let told = 0;
  first.onLookChange(() => told++);
  first.setLook({ board: "walnut" });
  first.setLook({ pieces: "celtic" });
  assert.equal(told, 2);
  assert.deepEqual(page, { theme: "classic", board: "walnut", pieces: "celtic", effects: "on" });
  const next = await load();
  assert.deepEqual(next.getLook(), { theme: "classic", board: "walnut", pieces: "celtic", effects: null });
});

test("effects follow the computer's setting until you choose", async () => {
  lessMotion = true;
  const first = await load();
  assert.equal(first.effectsOn(), false);
  first.setLook({ effects: true });
  assert.equal(page.effects, "on");
  assert.equal((await load()).effectsOn(), true);
});

test("strange or old saved values fall back, one by one", async () => {
  for (const [text, expected] of [
    ["not json", { theme: "classic", board: null, pieces: null, effects: null }],
    ["null", { theme: "classic", board: null, pieces: null, effects: null }],
    ['{"theme":"gone","board":"sage","pieces":"<b>"}', { theme: "classic", board: "sage", pieces: null, effects: null }],
    ['{"board":"toString"}', { theme: "classic", board: null, pieces: null, effects: null }],
  ]) {
    saved.look = text;
    assert.deepEqual((await load()).getLook(), expected, text);
  }
});

test("blocked storage: the choice still works until the page closes", async () => {
  globalThis.localStorage = {
    getItem() {
      throw new Error("blocked");
    },
    setItem() {
      throw new Error("blocked");
    },
  };
  const { getLook, setLook } = await load();
  setLook({ board: "plum" });
  assert.equal(getLook().board, "plum");
  assert.equal(page.board, "plum");
});

test("the small script in the page's head shows the same look before the first paint", async () => {
  const { getLook, LOOK_SCRIPT, THEMES } = await load();
  const looks = [undefined, "not json", '{"theme":"gone","board":"nope"}', '{"board":"sage","pieces":"fantasy"}', '{"effects":false}', '{"effects":1}'];
  for (const theme of Object.keys(THEMES)) looks.push(JSON.stringify({ theme }), JSON.stringify({ theme, board: "mist" }));
  for (const text of looks) {
    if (text === undefined) delete saved.look;
    else saved.look = text;
    for (const key of Object.keys(page)) delete page[key];
    new Function(LOOK_SCRIPT)();
    const next = await load();
    assert.deepEqual(page, { ...next.shown(next.getLook()), effects: next.effectsOn() ? "on" : "off" }, String(text));
  }
  assert.ok(getLook());
  assert.ok(!LOOK_SCRIPT.includes("<"), "safe inside a <script> tag");
});

test("every board, piece set and theme has its styles, names and pictures", async () => {
  const { BOARDS, PIECE_SETS, THEMES } = await load();
  for (const board of Object.keys(BOARDS)) assert.ok(CSS.includes(`[data-board="${board}"]`), board);
  for (const set of Object.keys(PIECE_SETS)) {
    assert.ok(CSS.includes(`url("/pieces/${set}.svg")`), set);
    assert.ok(existsSync(`public/pieces/${set}.svg`), set);
  }
  for (const [theme, { board, pieces }] of Object.entries(THEMES)) {
    assert.ok(board in BOARDS && pieces in PIECE_SETS, theme);
    if (theme !== "classic") assert.ok(existsSync(`public/themes/${theme}.svg`), theme);
  }
  for (const { name } of [...Object.values(BOARDS), ...Object.values(PIECE_SETS), ...Object.values(THEMES)]) {
    assert.equal(name.length, 2);
  }
});

test("every piece set has an author and a licence that allows any use", async () => {
  const { PIECE_SETS, THEMES } = await load();
  const licences = readFileSync("public/pieces/LICENSES.txt", "utf8");
  for (const [set, { author, licence }] of Object.entries(PIECE_SETS)) {
    assert.ok(author && licences.includes(author), set);
    assert.ok(!/NC|non-?commercial|GPL/i.test(licence), `${set}: ${licence}`);
  }
  // every original is offered; the rest are the themes' own, made from them
  const originals = readdirSync("assets/pieces");
  // and nothing is left over from a set or theme that's gone
  assert.deepEqual(readdirSync("public/pieces").sort(), ["LICENSES.txt", ...Object.keys(PIECE_SETS).map((set) => `${set}.svg`)].sort());
  assert.deepEqual(readdirSync("public/themes").sort(), Object.keys(THEMES).filter((name) => name !== "classic").map((name) => `${name}.svg`).sort());
  for (const set of originals) assert.ok(set in PIECE_SETS, set);
  const made = readFileSync("scripts/build-pieces.mjs", "utf8");
  for (const set of Object.keys(PIECE_SETS)) assert.ok(licences.includes(`${set}.svg`), `${set} is missing in LICENSES.txt`);
  for (const set of Object.keys(PIECE_SETS)) assert.ok(originals.includes(set) || made.includes(`\n  ${set}: {`), set);
});

const light = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a, b) => (Math.max(light(a), light(b)) + 0.05) / (Math.min(light(a), light(b)) + 0.05);

test("every theme's text is easy to read (contrast 4.5 or more)", async () => {
  const { THEMES } = await load();
  const block = (start) => CSS.slice(CSS.indexOf(start), CSS.indexOf("}", CSS.indexOf(start)));
  const shared = block('[data-theme]:where(:not([data-theme="classic"])) {'); // as strong as a theme's own rule, and before it
  for (const theme of Object.keys(THEMES).filter((name) => name !== "classic")) {
    const own = block(`[data-theme="${theme}"] {`);
    const color = (name) => (own + shared).match(new RegExp(`--${name}: (#[0-9a-f]{6})`))?.[1] ?? assert.fail(`${theme}: ${name}`);
    const pairs = [["color-on-action", "color-action"], ["color-ink", "color-square"], ["color-paper", "color-win"], ["color-paper", "color-loss"]];
    for (const page of ["color-paper", "color-card"]) {
      for (const text of ["color-ink", "color-muted", "color-win", "color-loss"]) pairs.push([text, page]);
    }
    for (const mark of ["brilliant", "great", "best", "good", "inaccuracy", "mistake", "blunder"]) {
      pairs.push([`rate-${mark}`, "color-card"], ["color-paper", `rate-${mark}`]);
    }
    const weak = pairs.map(([a, b]) => [a, b, contrast(color(a), color(b)).toFixed(2)]).filter(([, , c]) => c < 4.5);
    assert.deepEqual(weak, [], theme);
  }
});
