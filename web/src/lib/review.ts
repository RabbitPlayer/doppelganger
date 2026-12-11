// Shapes of the after-game review the Python backend (api/app/twin/review.py) sends back.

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
};

export type Review = { status: "ok" | "no_engine"; better_elo: number; moments: Moment[] };

export type TryResult = {
  san: string;
  verdict: "good" | "better" | "mistake" | "same";
  win_best: number;
  win_after: number;
  message: string;
};

/** Engine score in pawns from your side, e.g. "+5.8", "−0.3", or "mate" when someone has a forced mate. */
export function pawns(cp: number): string {
  if (Math.abs(cp) >= 99_000) return cp > 0 ? "you mate" : "your twin mates";
  const value = (Math.abs(cp) / 100).toFixed(1);
  if (value === "0.0") return "0.0"; // no "−0.0"
  return cp > 0 ? `+${value}` : `−${value}`;
}
