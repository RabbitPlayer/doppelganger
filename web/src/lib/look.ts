// The look: theme, board colours and piece set, remembered in this browser. The styles are in src/app/looks.css;
// here we only choose which of them apply, as data-theme / data-board / data-pieces / data-effects on <html>.
// No imports on purpose: tests/look.test.mjs runs this file as it is.

type Names = readonly [english: string, russian: string];
const names = (...both: Names): Names => both;

export const BOARDS = {
  mist: { name: names("Mist", "Туман") },
  walnut: { name: names("Walnut", "Орех") },
  sage: { name: names("Sage", "Шалфей") },
  plum: { name: names("Plum", "Слива") },
  slate: { name: names("Slate", "Графит") },
  bloodmoon: { name: names("Moonlit", "Под луной") },
  rosewindow: { name: names("Ruby glass", "Рубин") },
  velvet: { name: names("Velvet", "Бархат") },
  neonsign: { name: names("Midnight", "Полночь") },
  voltage: { name: names("Voltage", "Ток") },
  plasma: { name: names("Plasma", "Плазма") },
} as const satisfies Record<string, { name: Names }>;

// Only sets that allow any use, also in a paid product. Full licence texts: public/pieces/LICENSES.txt.
const CHESSNUT = { author: "Alexis Luengas", licence: "Apache 2.0", link: "https://github.com/LexLuengas/chessnut-pieces" };
const CHESS_ART = { author: "Maurizio Monge", licence: "MIT", link: "https://github.com/maurimo/chess-art" };
export const PIECE_SETS = {
  classic: {
    name: names("Classic", "Классика"),
    author: "Colin M.L. Burnett",
    licence: "BSD",
    link: "https://commons.wikimedia.org/wiki/Category:SVG_chess_pieces",
  },
  chessnut: {
    name: names("Chestnut", "Каштан"),
    ...CHESSNUT,
  },
  celtic: { name: names("Celtic", "Кельты"), ...CHESS_ART },
  fantasy: { name: names("Fantasy", "Фэнтези"), ...CHESS_ART },
  spatial: { name: names("Regal", "Корона"), ...CHESS_ART },
  rhosgfx: { name: names("Toy", "Игрушки"), author: "RhosGFX", licence: "CC0 1.0", link: "https://rhosgfx.itch.io/" },
  // The themes' own: the sets above in other colours (scripts/build-pieces.mjs)
  bloodmoon: { name: names("Thorns", "Шипы"), ...CHESS_ART },
  rosewindow: { name: names("Cathedral", "Собор"), ...CHESS_ART },
  velvet: { name: names("Lacquer", "Лак"), ...CHESS_ART },
  neonsign: { name: names("Tubes", "Неон"), ...CHESS_ART },
  voltage: { name: names("Voltage", "Ток"), ...CHESSNUT },
  plasma: { name: names("Plasma", "Плазма"), ...CHESS_ART },
} as const satisfies Record<string, { name: Names; author: string; licence: string; link: string }>;

export type BoardName = keyof typeof BOARDS;
export type PieceSet = keyof typeof PIECE_SETS;

// A theme dresses the whole page and brings its own board and pieces; you can still pick others.
export const THEMES = {
  classic: { name: names("Classic", "Классика"), board: "mist", pieces: "classic" },
  bloodmoon: { name: names("Blood Moon", "Кровавая луна"), board: "bloodmoon", pieces: "bloodmoon" },
  rosewindow: { name: names("Rose Window", "Витраж"), board: "rosewindow", pieces: "rosewindow" },
  velvet: { name: names("Velvet", "Бархат"), board: "velvet", pieces: "velvet" },
  neonsign: { name: names("Neon Sign", "Неоновая вывеска"), board: "neonsign", pieces: "neonsign" },
  voltage: { name: names("High Voltage", "Высокое напряжение"), board: "voltage", pieces: "voltage" },
  plasma: { name: names("Plasma", "Плазма"), board: "plasma", pieces: "plasma" },
} as const satisfies Record<string, { name: Names; board: BoardName; pieces: PieceSet }>;

export type ThemeName = keyof typeof THEMES;
/** null: the theme's own board or pieces; for effects (sparks, glows), what the computer asks for. */
export type Look = { theme: ThemeName; board: BoardName | null; pieces: PieceSet | null; effects: boolean | null };

export const FIRST_LOOK: Look = { theme: "classic", board: null, pieces: null, effects: null };
const STORAGE_KEY = "look";

const known = <T extends object>(list: T, name: unknown): name is keyof T =>
  typeof name === "string" && Object.hasOwn(list, name);

/** What's really on the screen: the theme's own board and pieces filled in. */
export function shown(look: Look): { theme: ThemeName; board: BoardName; pieces: PieceSet } {
  const theme = THEMES[look.theme];
  return { theme: look.theme, board: look.board ?? theme.board, pieces: look.pieces ?? theme.pieces };
}

/** Are sparks and glows on? Your choice, else "reduced motion" in the computer's settings turns them off. */
export function effectsOn(look: Look = getLook()): boolean {
  return look.effects ?? !matchMedia("(prefers-reduced-motion: reduce)").matches;
}

let current: Look | null = null; // null: not read yet
const listeners = new Set<() => void>();

export function getLook(): Look {
  if (current === null) {
    let saved: Record<string, unknown> | null = null;
    try {
      saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null");
    } catch {
      // storage is blocked, or not ours: start with the first look
    }
    current = {
      theme: known(THEMES, saved?.theme) ? saved.theme : FIRST_LOOK.theme,
      board: known(BOARDS, saved?.board) ? saved.board : null,
      pieces: known(PIECE_SETS, saved?.pieces) ? saved.pieces : null,
      effects: typeof saved?.effects === "boolean" ? saved.effects : null,
    };
  }
  return current;
}

export function setLook(change: Partial<Look>): void {
  current = { ...getLook(), ...change };
  Object.assign(document.documentElement.dataset, shown(current), { effects: effectsOn(current) ? "on" : "off" });
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(current));
  } catch {
    // not remembered, but it works for now
  }
  listeners.forEach((tell) => tell());
}

export function onLookChange(tell: () => void): () => void {
  listeners.add(tell);
  return () => listeners.delete(tell);
}

/** Runs in <head>, before anything is drawn, so a page never flashes in the wrong look. */
export const LOOK_SCRIPT = `(function(){
var T=${JSON.stringify(Object.fromEntries(Object.entries(THEMES).map(([name, t]) => [name, [t.board, t.pieces]])))},
B=${JSON.stringify(Object.keys(BOARDS))},P=${JSON.stringify(Object.keys(PIECE_SETS))},s;
try{s=JSON.parse(localStorage.getItem("${STORAGE_KEY}"))}catch(e){}
s=s||{};
var t=Object.hasOwn(T,s.theme)?s.theme:"${FIRST_LOOK.theme}",d=document.documentElement.dataset;
d.theme=t;d.board=B.includes(s.board)?s.board:T[t][0];d.pieces=P.includes(s.pieces)?s.pieces:T[t][1];
d.effects=(typeof s.effects=="boolean"?s.effects:!matchMedia("(prefers-reduced-motion: reduce)").matches)?"on":"off"})()`;
