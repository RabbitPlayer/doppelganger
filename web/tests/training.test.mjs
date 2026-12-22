// Run from web/: npm test
import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";

import * as training from "../src/lib/training.ts";

const { addDays, dayOf, dueCount, forget, loadStore, record, saveStore, session } = training;
const TODAY = "2026-12-22";
const mistake = (id, extra = {}) => ({ id, token: `token-${id}`, moves: [], ...extra });
const ids = (list) => list.map((m) => m.id);

let saved;
beforeEach(() => {
  saved = {};
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: { getItem: (key) => saved[key] ?? null, setItem: (key, value) => void (saved[key] = value) },
  });
});

test("days follow the calendar, over the end of a month and a year", () => {
  assert.equal(dayOf(new Date(2026, 0, 5, 23, 59)), "2026-01-05");
  assert.equal(addDays("2026-12-30", 3), "2027-01-02");
  assert.equal(addDays("2028-02-28", 1), "2028-02-29");
});

test("fixed comes back in 3 days, then 10, then it's done", () => {
  let store = record({}, mistake("a"), true, TODAY);
  assert.equal(store.a.due, "2026-12-25");
  store = record(store, mistake("a"), true, "2026-12-25");
  assert.equal(store.a.due, "2027-01-04");
  store = record(store, mistake("a"), true, "2027-01-04");
  assert.equal(store.a.due, null);
  assert.deepEqual(session(store, [mistake("a")], "2030-01-01"), []);
});

test("not fixed comes back tomorrow, and a failed check starts over", () => {
  let store = record({}, mistake("a"), true, TODAY);
  store = record(store, mistake("a"), false, "2026-12-25");
  assert.equal(store.a.due, "2026-12-26");
  store = record(store, mistake("a"), true, "2026-12-26");
  assert.equal(store.a.due, "2026-12-29");
});

test("a session: the ones that are back first, longest waiting first, then new ones, 5 at most", () => {
  let store = record({}, mistake("late"), false, "2026-12-10");
  store = record(store, mistake("later"), false, "2026-12-15");
  store = record(store, mistake("resting"), true, TODAY);
  const found = ["n1", "resting", "n2", "n3", "n4"].map((id) => mistake(id));
  assert.equal(dueCount(store, TODAY), 2);
  assert.deepEqual(ids(session(store, found, TODAY)), ["late", "later", "n1", "n2", "n3"]);
  assert.deepEqual(ids(session(store, found, TODAY, new Set(["late", "n1"]))), ["later", "n2", "n3", "n4"]);
});

test("a mistake whose game is no longer among the newest still comes back; otherwise the fresh copy is used", () => {
  const store = record({}, mistake("a", { token: "old" }), false, "2026-12-01");
  assert.equal(session(store, [], TODAY)[0].token, "old");
  assert.equal(session(store, [mistake("a", { token: "new" })], TODAY)[0].token, "new");
});

test("at most 100 are kept: done ones go first, then the longest unseen, never the newest", () => {
  let store = {};
  for (let i = 0; i < 100; i++) store = record(store, mistake(`m${i}`), false, addDays("2026-01-01", i));
  store.m50 = { ...store.m50, due: null };
  store = record(store, mistake("x"), true, "2026-12-01");
  assert.equal(Object.keys(store).length, 100);
  assert.ok(!("m50" in store) && "m0" in store && "x" in store);
  store = record(store, mistake("y"), true, "2026-12-01");
  assert.ok(!("m0" in store) && "y" in store);
});

test("saved per player, whatever the capitals; one can be forgotten", () => {
  const store = record({}, mistake("a"), true, TODAY);
  assert.equal(saveStore("lichess", "Someone", store), true);
  assert.equal(saveStore("chesscom", "someone", {}), true);
  assert.deepEqual(loadStore("lichess", "someone"), store);
  assert.deepEqual(loadStore("chesscom", "Someone"), {});
  assert.deepEqual(forget(store, "a"), {});
});

test("damaged or blocked storage starts fresh instead of breaking the page", () => {
  for (const bad of ["{oops", "[]", "null", '{"lichess/a": 5}', '{"lichess/a": {"x": null, "y": {"mistake": {}}}}']) {
    saved.train = bad;
    assert.deepEqual(loadStore("lichess", "a"), {});
  }
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    get() {
      throw new Error("blocked");
    },
  });
  assert.deepEqual(loadStore("lichess", "a"), {});
  assert.equal(saveStore("lichess", "a", {}), false);
});
