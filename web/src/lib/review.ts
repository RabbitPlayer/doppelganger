// Shapes of the after-game review the Python backend (api/app/twin/review.py) sends back.

import type { Translate } from "./i18n";

export type MoveScore = {
  uci: string;
  san: string;
  cp: number; // engine score after the move, in centipawns, from your side
  win: number; // your winning chances after the move (0-100)
};

export type Moment = {
  ply: number; // half-move index of your move (0 = White's first move)
  move_number: number;
  fen: string; // the position before your move
  played: MoveScore;
  better: MoveScore; // Twin +200's move
  cp_before: number;
  win_before: number;
  drop: number; // points of winning chances your move lost
  kind: string;
  explanation: string;
  play_on_token: string; // stamp for "Play on from here" (the game up to this moment)
  try_token: string; // stamp for "Try again" on this position
};

/** One of your best moves: Brilliant !! (a good sacrifice few players would find) or Great ! (the only good move). */
export type Highlight = {
  ply: number;
  move_number: number;
  fen: string; // the position before your move
  uci: string;
  san: string;
  label: "brilliant" | "great";
  symbol: "!!" | "!";
  win_before: number;
  win_after: number;
  explanation: string;
};

// no_engine: Stockfish isn't installed on the server. engine_failed: it stopped mid-review (trying again helps).
export type Review = {
  status: "ok" | "no_engine" | "engine_failed";
  better_elo: number;
  moments: Moment[];
  highlights?: Highlight[]; // your brilliant and great moves, in game order
};

export type TryResult = {
  san: string;
  verdict: "good" | "better" | "mistake" | "same";
  win_best: number;
  win_after: number;
  message: string;
};

/** Engine score in pawns from your side, e.g. "+5.8", "−0.3", or "mate for you" when someone has a forced mate. */
export function pawns(cp: number, t: Translate): string {
  if (Math.abs(cp) >= 99_000) return cp > 0 ? t("mate for you", "мат в твою пользу") : t("mate for your twin", "мат в пользу двойника");
  const fixed = (Math.abs(cp) / 100).toFixed(1);
  const value = t(fixed, fixed.replace(".", ","));
  if (fixed === "0.0") return value; // no "−0.0"
  return cp > 0 ? `+${value}` : `−${value}`;
}
