// The game's sounds. All of them are made here, in code (Web Audio): no sound files, nothing copied from another site.
// No imports on purpose: tests/sounds.test.mjs runs this file as it is.

export type SoundName = "move" | "capture" | "check" | "great" | "brilliant" | "win";

const VOLUME = 0.3; // of full volume: quiet next to music or a video
const LATE_MS = 800; // a sound that couldn't start by then is dropped (the first one on a page can need 0.4 s)
const CHIME_GAP_MS = 1000; // two cards coming into view together chime once

// ---- Which sound ----

/** The sound of a move, from its notation: "Nf3", "exd5", "Qh5+". */
export function moveSound(san: string): SoundName {
  if (/[+#]$/.test(san)) return "check";
  return san.includes("x") ? "capture" : "move";
}

/** The extra chime for a rated move. Only good news has one: a blunder stays silent. */
export function ratingSound(label: string): "great" | "brilliant" | null {
  return label === "brilliant" || label === "great" ? label : null;
}

// ---- On / off, remembered in this browser ----

const STORAGE_KEY = "sounds";
let on: boolean | null = null; // null: not read yet
const listeners = new Set<() => void>();

export function soundsOn(): boolean {
  if (on === null) {
    try {
      on = localStorage.getItem(STORAGE_KEY) !== "off";
    } catch {
      on = true; // storage is blocked: the switch still works until the page closes
    }
  }
  return on;
}

export function setSoundsOn(value: boolean): void {
  on = value;
  try {
    localStorage.setItem(STORAGE_KEY, value ? "on" : "off");
  } catch {
    // not remembered, but it works for now
  }
  listeners.forEach((tell) => tell());
}

export function onSoundsChange(tell: () => void): () => void {
  listeners.add(tell);
  return () => listeners.delete(tell);
}

// ---- Playing ----

let context: AudioContext | null = null;
let lastChime = { name: "", at: -Infinity };

/** Play a sound now (or `delay` seconds from now). Does nothing when sounds are off or the browser doesn't allow them. */
export function playSound(name: SoundName, delay = 0): void {
  if (!soundsOn()) return;
  void start(name, delay).catch(() => {}); // a missing sound must never break the game
}

/** Browsers only allow sound after a tap: call this from one (Start game), so the twin's first move is heard too. */
export function wakeSounds(): void {
  if (soundsOn()) void running().catch(() => {});
}

async function running(): Promise<AudioContext | null> {
  if (typeof AudioContext === "undefined") return null;
  if (typeof navigator !== "undefined" && navigator.userActivation?.hasBeenActive === false) return null;
  context ??= new AudioContext();
  if (context.state !== "running") await context.resume();
  return context;
}

async function start(name: SoundName, delay: number) {
  const asked = performance.now();
  const ctx = await running();
  if (!ctx || performance.now() - asked > LATE_MS) return;
  if (name === "great" || name === "brilliant") {
    const betterNews = name === "brilliant" && lastChime.name === "great";
    if (asked - lastChime.at < CHIME_GAP_MS && !betterNews) return;
    lastChime = { name, at: asked };
  }
  makeSound(ctx, name, ctx.currentTime + delay);
}

// ---- The sounds ----

type Tone = { at?: number; from: number; to?: number; length: number; volume: number; type?: OscillatorType; attack?: number };
type Knock = { at?: number; pitch: number; length: number; volume: number };

/** Build one sound, starting at `time`. Also used to draw it into a file or measure it (any kind of audio context). */
export function makeSound(ctx: BaseAudioContext, name: SoundName, time: number): void {
  const out = ctx.createGain();
  out.gain.value = VOLUME;
  out.connect(ctx.destination);

  function fade(volume: number, begin: number, attack: number, length: number) {
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.0001, begin);
    gain.gain.linearRampToValueAtTime(volume, begin + attack);
    gain.gain.exponentialRampToValueAtTime(0.0001, begin + length);
    gain.connect(out);
    return gain;
  }
  function tone({ at = 0, from, to = from, length, volume, type = "sine", attack = 0.004 }: Tone) {
    const begin = time + at;
    const osc = ctx.createOscillator();
    osc.type = type;
    osc.frequency.setValueAtTime(from, begin);
    if (to !== from) osc.frequency.exponentialRampToValueAtTime(to, begin + length);
    osc.connect(fade(volume, begin, attack, length));
    osc.start(begin);
    osc.stop(begin + length);
  }
  // A short burst of noise around one pitch: wood on wood.
  function knock({ at = 0, pitch, length, volume }: Knock) {
    const begin = time + at;
    const buffer = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * length), ctx.sampleRate);
    const samples = buffer.getChannelData(0);
    for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
    const noise = ctx.createBufferSource();
    noise.buffer = buffer;
    const filter = ctx.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.value = pitch;
    filter.Q.value = 1.2;
    noise.connect(filter);
    filter.connect(fade(volume, begin, 0.001, length));
    noise.start(begin);
  }
  // A small bell: the note, and a higher, shorter one that isn't quite in tune with it (that makes it ring).
  function bell(at: number, pitch: number, length: number, volume: number) {
    tone({ at, from: pitch, length, volume });
    tone({ at, from: pitch * 2.76, length: length * 0.45, volume: volume * 0.25, attack: 0.002 });
  }

  switch (name) {
    case "move":
      knock({ pitch: 1700, length: 0.035, volume: 0.7 });
      tone({ from: 330, to: 190, length: 0.07, volume: 0.45 });
      break;
    case "capture": // two pieces meet: a harder knock and its echo
      knock({ pitch: 1200, length: 0.05, volume: 1 });
      tone({ from: 260, to: 120, length: 0.11, volume: 0.6 });
      knock({ at: 0.055, pitch: 2100, length: 0.035, volume: 0.5 });
      break;
    case "check": // the tap, and two quick notes going up
      knock({ pitch: 1700, length: 0.035, volume: 0.6 });
      tone({ at: 0.03, from: 587.3, length: 0.13, volume: 0.3, type: "triangle" });
      tone({ at: 0.11, from: 784, length: 0.2, volume: 0.3, type: "triangle" });
      break;
    case "great": // two soft bells
      tone({ from: 784, length: 0.45, volume: 0.28, attack: 0.012 });
      tone({ at: 0.1, from: 1174.7, length: 0.55, volume: 0.24, attack: 0.012 });
      break;
    case "brilliant": // four bright bells running up, then glitter, like the sparks flying out
      bell(0, 1318.5, 0.4, 0.3);
      bell(0.06, 1661.2, 0.4, 0.28);
      bell(0.12, 1975.5, 0.45, 0.28);
      bell(0.18, 2637, 0.72, 0.32);
      tone({ at: 0.3, from: 3951, length: 0.16, volume: 0.09 });
      tone({ at: 0.39, from: 5274, length: 0.16, volume: 0.07 });
      tone({ at: 0.48, from: 4699, length: 0.16, volume: 0.06 });
      tone({ at: 0.58, from: 6272, length: 0.2, volume: 0.04 });
      break;
    case "win": // a small fanfare: three steps up and a held chord
      tone({ from: 523.3, length: 0.16, volume: 0.3, type: "triangle" });
      tone({ at: 0.11, from: 659.3, length: 0.16, volume: 0.3, type: "triangle" });
      tone({ at: 0.22, from: 784, length: 0.6, volume: 0.22, type: "triangle", attack: 0.01 });
      tone({ at: 0.33, from: 1046.5, length: 0.62, volume: 0.28, type: "triangle", attack: 0.01 });
      tone({ at: 0.33, from: 659.3, length: 0.55, volume: 0.16, type: "triangle", attack: 0.01 });
      break;
  }
}
