// Shapes of the twin data the Python backend (api/app/twin/) sends back.

import { callApi, type Platform } from "./report";

export type LevelKey = "twin" | "plus100" | "plus200";

export type Level = {
  key: LevelKey;
  name: string; // "Twin", "Twin +100", "Twin +200"
  elo: number;
  maia_group: string; // Maia-2's rating group, e.g. "1600–1699", "under 1100", "2000+"
  same_as: LevelKey | null; // set when this level would play like a lower one
  beginner_chance?: number; // under 1100 (needs the engine): how often (0-1) it plays a weaker Maia-2 idea on purpose
};

export type SpeedInfo = {
  speed: string; // "bullet", "blitz", ...
  label: string; // "Bullet"
  rating: number;
  games: number;
  book_games: number;
  book_uses_all_games: boolean;
  model: "blitz" | "rapid";
  levels: Level[];
};

export type Quality =
  | { status: "measuring" | "not_started" | "too_few_games" }
  | { status: "failed"; message: string }
  | {
      status: "done";
      games: number;
      test_games: number;
      positions: number;
      small_sample: boolean;
      twin_pct: number;
      twin_sampled_pct: number;
      maia_pct: number;
      random_pct: number;
      book_share_pct: number;
      book_twin_pct: number | null;
      book_maia_pct: number | null;
    };

export type TwinInfo = {
  empty?: boolean;
  player: { platform: Platform; username: string };
  games: number;
  min_speed_games: number;
  speeds: SpeedInfo[];
  default_speed: string;
  safety_check: boolean; // +100 / +200 skip blunders (Stockfish on the server)
  quality: Quality;
};

export type TwinMove = {
  uci: string;
  san: string;
  source: "book" | "maia";
  detail: string;
  times_played: number | null;
  times_total: number | null;
  probability: number | null;
  skipped: number; // +100 / +200: Maia ideas the safety check ruled out
  on_purpose?: boolean; // under 1100: one of Maia-2's weaker ideas, played on purpose
  token: string; // the server's stamp for the game so far: send it with the next move and the review (fair play)
};

export type TwinInfoResult = { ok: true; info: TwinInfo } | { ok: false; status: number; message: string };

export async function fetchTwinInfo(platform: Platform, username: string): Promise<TwinInfoResult> {
  let response: Response;
  try {
    response = await callApi(`/twin/${platform}/${encodeURIComponent(username)}`);
  } catch {
    return {
      ok: false,
      status: 503,
      message: "The twin server isn't running. Start it with the command in the README, then reload this page.",
    };
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    return { ok: false, status: response.status, message: body.detail ?? "Something went wrong building your twin." };
  }
  return { ok: true, info: await response.json() };
}

/** Forward a request from the browser to the Python backend and pass its answer straight back. */
export async function forwardToApi(path: string, init?: RequestInit): Promise<Response> {
  try {
    const response = await callApi(path, init);
    return new Response(await response.text(), {
      status: response.status,
      headers: { "Content-Type": "application/json" },
    });
  } catch {
    return Response.json({ detail: "The twin server isn't running." }, { status: 503 });
  }
}
