// Run from web/: node --test tests/   (Node runs the TypeScript file as it is; no test package needed)
import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";

let started; // every tone or noise that began to play
let saved; // what the browser remembers

const param = () => ({ value: 0, setValueAtTime() {}, linearRampToValueAtTime() {}, exponentialRampToValueAtTime() {} });
const node = (extra = {}) => ({ connect: (next) => next, gain: param(), frequency: param(), Q: param(), ...extra });
const source = () => node({ start: (at) => started.push(at), stop() {} });

class FakeAudioContext {
  static state = "running";
  state = FakeAudioContext.state;
  sampleRate = 8000;
  currentTime = 0;
  destination = node();
  resume() {
    return this.state === "running" ? Promise.resolve() : new Promise(() => {}); // a browser waits for a tap
  }
  createGain = () => node();
  createBiquadFilter = () => node();
  createOscillator = source;
  createBufferSource = source;
  createBuffer = (_channels, length) => ({ getChannelData: () => new Float32Array(length) });
}

let fresh = 0;
async function load() {
  return import(`../src/lib/sounds.ts?${fresh++}`); // a new copy each time, like loading the page again
}
const settle = () => new Promise((resolve) => setTimeout(resolve, 5));

beforeEach(() => {
  started = [];
  saved = {};
  FakeAudioContext.state = "running";
  globalThis.AudioContext = FakeAudioContext;
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: { getItem: (k) => saved[k] ?? null, setItem: (k, v) => void (saved[k] = v) },
  });
});

test("a move, a capture and a check sound different", async () => {
  const { moveSound } = await load();
  assert.equal(moveSound("Nf3"), "move");
  assert.equal(moveSound("O-O"), "move");
  assert.equal(moveSound("exd5"), "capture");
  assert.equal(moveSound("Qh5+"), "check");
  assert.equal(moveSound("Qxf7+"), "check");
  assert.equal(moveSound("Qxf7#"), "check");
});

test("only brilliant and great moves have a chime; blunders are silent", async () => {
  const { ratingSound } = await load();
  assert.equal(ratingSound("brilliant"), "brilliant");
  assert.equal(ratingSound("great"), "great");
  for (const label of ["best", "good", "inaccuracy", "mistake", "blunder"]) assert.equal(ratingSound(label), null);
});

test("sounds are on at first, and the choice is remembered", async () => {
  const first = await load();
  assert.equal(first.soundsOn(), true);
  let told = 0;
  first.onSoundsChange(() => told++);
  first.setSoundsOn(false);
  assert.equal(first.soundsOn(), false);
  assert.equal(told, 1);
  const nextVisit = await load();
  assert.equal(nextVisit.soundsOn(), false);
  nextVisit.setSoundsOn(true);
  assert.equal((await load()).soundsOn(), true);
});

test("the switch still works when the browser can't remember anything", async () => {
  Object.defineProperty(globalThis, "localStorage", { configurable: true, get: () => { throw new Error("blocked"); } });
  const { soundsOn, setSoundsOn } = await load();
  assert.equal(soundsOn(), true);
  setSoundsOn(false);
  assert.equal(soundsOn(), false);
});

test("nothing plays when sounds are off", async () => {
  const { playSound, setSoundsOn } = await load();
  setSoundsOn(false);
  playSound("move");
  await settle();
  assert.equal(started.length, 0);
  setSoundsOn(true);
  playSound("move");
  await settle();
  assert.ok(started.length > 0);
});

test("two chimes at once become one, but a brilliant move is never lost behind a great one", async () => {
  const { playSound } = await load();
  playSound("great");
  await settle();
  const one = started.length;
  playSound("great");
  await settle();
  assert.equal(started.length, one);
  playSound("brilliant");
  await settle();
  const both = started.length;
  assert.ok(both > one);
  playSound("brilliant");
  await settle();
  assert.equal(started.length, both);
  playSound("move"); // ordinary moves always tap
  await settle();
  assert.ok(started.length > both);
});

test("a browser that blocks sound doesn't play it late, and nothing breaks", async () => {
  FakeAudioContext.state = "suspended";
  const { playSound } = await load();
  playSound("brilliant");
  await settle();
  assert.equal(started.length, 0);
  delete globalThis.AudioContext;
  const old = await load();
  old.playSound("move");
  await settle();
  assert.equal(started.length, 0);
});

test("the first sound on a page still plays when the browser's audio starts slowly", async () => {
  const { playSound } = await load();
  globalThis.AudioContext = class extends FakeAudioContext {
    state = "suspended";
    resume() {
      return new Promise((resolve) => setTimeout(resolve, 450)); // measured in Edge: up to 0.4 s
    }
  };
  playSound("brilliant");
  await new Promise((resolve) => setTimeout(resolve, 500));
  assert.ok(started.length > 0);
});
