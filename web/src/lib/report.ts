// Shape of the report the Python backend (api/app/report.py) sends back.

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

export async function fetchReport(platform: Platform, username: string): Promise<ReportResult> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/report/${platform}/${encodeURIComponent(username)}`, { headers: apiHeaders() });
  } catch {
    return {
      ok: false,
      status: 503,
      message: "The report server isn't running. Start it with the command in the README, then reload this page.",
    };
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    return { ok: false, status: response.status, message: body.detail ?? "Something went wrong building the report." };
  }
  return { ok: true, report: await response.json() };
}

const ENDING_NAMES: Record<string, string> = {
  time: "On time",
  resign: "Resigned",
  mate: "Checkmate",
  abandoned: "Left the game",
  "draw-agreed": "Agreed",
  repetition: "Repetition",
  stalemate: "Stalemate",
  "insufficient-material": "Not enough material",
  "50-move-rule": "50-move rule",
  "timeout-vs-insufficient": "Time out, not enough material",
  "cheat-detected": "Fair-play ban",
};

export function endingName(code: string): string {
  return ENDING_NAMES[code] ?? code;
}
