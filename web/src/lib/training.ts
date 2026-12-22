// Fix your mistakes: which ones to train now, and when each comes back. Saved in this browser only (no accounts yet).
// Only types are imported on purpose: tests/training.test.mjs runs this file as it is.

import type { Lang } from "./i18n";

export const SESSION_SIZE = 5;
export const HOLD_MOVES = 5; // the server's number (api/app/twin/training.py)
const MAX_SAVED = 100;
const NEXT_DAY = 1; // not fixed, or a failed check
const REST_DAYS = [3, 10]; // fixed once, fixed twice in a row; after the third time it's done
const DONE = REST_DAYS.length + 1;

/** One mistake from your real games, as the Python backend (api/app/twin/mistakes.py) sends it. */
export type Mistake = {
  id: string;
  url: string;
  played_at: number; // unix seconds
  speed: string;
  color: "white" | "black";
  score: number; // 1 win, 0.5 draw, 0 loss
  my_rating: number;
  opp_rating: number;
  move_number: number;
  moves: string[]; // the game before the mistake, in UCI
  fen: string;
  uci: string; // the mistake
  san: string;
  label: "mistake" | "blunder";
  drop: number;
  win_before: number;
  win_after: number;
  kind: string;
  text: Record<Lang, string>;
  token: string; // the server's stamp (fair play)
};

export type Scan = {
  status: "scanning" | "done" | "failed" | "no_engine";
  games_done: number;
  games_total: number;
  mistakes: Mistake[];
};

export type Saved = {
  mistake: Mistake;
  fixed: number; // times in a row
  due: string | null; // the day it comes back ("2026-12-25"), null: done
  last: string; // the day it was last trained
};
export type Store = Record<string, Saved>;

// ---- Days, by the player's own calendar ----

export function dayOf(date: Date): string {
  const two = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}`;
}

export function addDays(day: string, days: number): string {
  const [year, month, date] = day.split("-").map(Number);
  return dayOf(new Date(year, month - 1, date + days));
}

// ---- The schedule ----

/** After training a mistake: when it comes back. */
export function record(store: Store, mistake: Mistake, fixedNow: boolean, today: string): Store {
  const fixed = fixedNow ? (store[mistake.id]?.fixed ?? 0) + 1 : 0;
  const due = !fixedNow ? addDays(today, NEXT_DAY) : fixed >= DONE ? null : addDays(today, REST_DAYS[fixed - 1]);
  const next: Store = { ...store, [mistake.id]: { mistake, fixed, due, last: today } };
  const extra = Object.keys(next).length - MAX_SAVED;
  if (extra <= 0) return next;
  // Too many: let go of the done ones first, then of those not seen for the longest time.
  const order = Object.entries(next)
    .filter(([id]) => id !== mistake.id)
    .sort(([, a], [, b]) => Number(a.due !== null) - Number(b.due !== null) || a.last.localeCompare(b.last));
  for (const [id] of order.slice(0, extra)) delete next[id];
  return next;
}

export function forget(store: Store, id: string): Store {
  const next = { ...store };
  delete next[id];
  return next;
}

function due(store: Store, today: string): Saved[] {
  return Object.values(store)
    .filter((s) => s.due !== null && s.due <= today)
    .sort((a, b) => (a.due as string).localeCompare(b.due as string));
}

export function dueCount(store: Store, today: string): number {
  return due(store, today).length;
}

/** What to train now: the ones that are back, longest waiting first, then new ones (`found` is biggest loss first). */
export function session(store: Store, found: Mistake[], today: string, skipped: ReadonlySet<string> = new Set()): Mistake[] {
  const fresh = new Map(found.map((m) => [m.id, m]));
  const back = due(store, today).map((s) => fresh.get(s.mistake.id) ?? s.mistake);
  const unseen = found.filter((m) => !(m.id in store));
  return [...back, ...unseen].filter((m) => !skipped.has(m.id)).slice(0, SESSION_SIZE);
}

// ---- Saved in this browser ----

const STORAGE_KEY = "train";

function readAll(): Record<string, Store> {
  try {
    const all = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}");
    return all && typeof all === "object" && !Array.isArray(all) ? all : {};
  } catch {
    return {}; // blocked or damaged: start fresh
  }
}

function owner(platform: string, username: string): string {
  return `${platform}/${username.toLowerCase()}`;
}

export function loadStore(platform: string, username: string): Store {
  const store = readAll()[owner(platform, username)];
  if (!store || typeof store !== "object") return {};
  return Object.fromEntries(Object.entries(store).filter(([, s]) => s?.mistake?.token && typeof s.last === "string"));
}

/** Returns false when the browser won't save (storage blocked or full). */
export function saveStore(platform: string, username: string, store: Store): boolean {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...readAll(), [owner(platform, username)]: store }));
    return true;
  } catch {
    return false;
  }
}
