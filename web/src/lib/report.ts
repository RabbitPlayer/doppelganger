// Shape of the report the Python backend (api/app/report.py) sends back.

import { type Lang, type Translate, translator, withLang, type Words } from "./i18n";

export type Platform = "lichess" | "chesscom";

export const PLATFORM_NAMES: Record<Platform, string> = { lichess: "Lichess", chesscom: "Chess.com" };

export type Bucket = {
  label: string;
  games: number;
  wins: number;
  draws: number;
  losses: number;
  score_pct: number | null;
  few: boolean;
};

export type Count = { label: string; games: number; pct: number | null };

export type Report = {
  empty?: boolean;
  player: { username: string; platform: Platform; profile_url?: string };
  sample: { games: number; from: string; to: string };
  ratings: { speed: string; rating: number }[];
  results: { overall: Bucket; by_color: Bucket[]; by_speed: Bucket[] };
  openings: {
    white_first_move: Bucket[];
    black_vs_e4: Bucket[];
    black_vs_d4: Bucket[];
    as_white: Bucket[];
    as_black: Bucket[];
  };
  endings: {
    wins: Count[];
    losses: Count[];
    draws: Count[];
    losses_on_time_pct: number | null;
    losses_on_time: number;
    total_losses: number;
  };
  opponents: Bucket[];
  length: Bucket[];
  style: {
    label: string;
    why: string;
    castled_pct: number;
    avg_castle_move: number | null;
    kingside_pct: number | null;
    early_queen_moves_per_game: number;
    capture_pct: number;
    check_pct: number;
  };
  engine: {
    games: number;
    accuracy: number | null;
    acpl: number | null;
    blunders_per_game: number | null;
    mistakes_per_game: number | null;
    inaccuracies_per_game: number | null;
    phases: { label: string; moves: number; blunders: number; blunder_rate_pct: number | null }[];
  } | null;
  train_first: { title: string; why: string; tip: string }[];
  summary: string[];
};

export type ReportResult = { ok: true; report: Report } | { ok: false; status: number; message: string };

/** Where the Python backend runs (server side only). */
export const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

/** Keys for the live backend's locks, added on the server only (the browser never sees them):
 * API_KEY is the backend's own key; HF_TOKEN gets through to a private Hugging Face Space. */
export function apiHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  if (process.env.API_KEY) headers.set("X-Api-Key", process.env.API_KEY);
  if (process.env.HF_TOKEN) headers.set("Authorization", `Bearer ${process.env.HF_TOKEN}`);
  return headers;
}

/** Said when the backend is still asleep after we waited for it. */
const WAKING: Words = [
  "The twin server is waking up (it sleeps after two days without visitors). Please try again in a minute.",
  "Сервер с двойниками просыпается (он засыпает, если два дня никто не заходит). Попробуй ещё раз через минуту.",
];
const WAKE_WAIT_MS = 120_000;

/** Call the backend from the server. The live backend sleeps after two days without visitors and the next call
 * wakes it; until it's up, Hugging Face answers with its own page instead of ours. Then wait and try again,
 * for up to two minutes. Throws only if the backend can't be reached at all. The answer is in `lang`. */
export async function callApi(apiPath: string, lang: Lang, init?: RequestInit): Promise<Response> {
  const path = withLang(apiPath, lang);
  // performance.now(), not Date.now(): Next.js refuses the clock while pre-rendering; this only measures a wait
  const giveUp = performance.now() + WAKE_WAIT_MS;
  for (let attempt = 0; ; attempt++) {
    // A retry needs its own signal, or Next.js hands back the first answer (it memoizes identical fetches in a render).
    const retry = attempt > 0 ? { signal: new AbortController().signal } : {};
    const response = await fetch(`${API_URL}${path}`, { ...init, ...retry, headers: apiHeaders(init?.headers) });
    const ours = response.headers.get("content-type")?.includes("application/json");
    if (ours || response.status < 500) return response;
    if (performance.now() > giveUp) return Response.json({ detail: translator(lang)(...WAKING) }, { status: 503 });
    await new Promise((resolve) => setTimeout(resolve, 3000));
  }
}

export async function fetchReport(platform: Platform, username: string, lang: Lang): Promise<ReportResult> {
  const t = translator(lang);
  let response: Response;
  try {
    response = await callApi(`/report/${platform}/${encodeURIComponent(username)}`, lang);
  } catch {
    return {
      ok: false,
      status: 503,
      message: t(
        "The report server isn't running. Start it with the command in the README, then reload this page.",
        "Сервер отчётов не запущен. Запусти его командой из README и обнови страницу.",
      ),
    };
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    return { ok: false, status: response.status, message: body.detail ?? t("Something went wrong building the report.", "Что-то пошло не так, отчёт не построен.") };
  }
  return { ok: true, report: await response.json() };
}

/** A brilliant move (!!) from one of your recent games on Lichess or Chess.com. */
export type BrilliantMove = {
  game_id: string;
  url: string;
  played_at: number;
  speed: string;
  color: "white" | "black";
  ply: number;
  move_number: number;
  fen: string; // the position before your move
  uci: string;
  san: string;
  sacrificed: string;
  win_before: number;
  win_after: number;
  explanation: string;
};

export type Brilliant =
  | { status: "done"; games: number; count: number; moves: BrilliantMove[] }
  | { status: "measuring" | "no_engine" | "failed" | "unavailable" };

/** How many brilliant moves the player made in their newest games, if that's already known (never waits for it). */
export async function fetchBrilliantCount(platform: Platform, username: string): Promise<number | null> {
  try {
    const response = await callApi(`/report/${platform}/${encodeURIComponent(username)}/brilliant`, "en");
    if (!response.ok) return null;
    const result: Brilliant = await response.json();
    return result.status === "done" ? result.count : null;
  } catch {
    return null;
  }
}

const ENDING_NAMES: Record<string, Words> = {
  time: ["On time", "По времени"],
  resign: ["Resigned", "Сдача"],
  mate: ["Checkmate", "Мат"],
  abandoned: ["Left the game", "Выход из игры"],
  "draw-agreed": ["Agreed", "По согласию"],
  repetition: ["Repetition", "Повторение"],
  stalemate: ["Stalemate", "Пат"],
  "insufficient-material": ["Not enough material", "Мало фигур"],
  "50-move-rule": ["50-move rule", "50 ходов"],
  "timeout-vs-insufficient": ["Time out, not enough material", "Время, мало фигур"],
  "cheat-detected": ["Fair-play ban", "Нечестная игра"],
};

export function endingName(code: string, t: Translate): string {
  const name = ENDING_NAMES[code];
  return name ? t(...name) : code;
}
