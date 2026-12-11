// How a game ended, in plain English. `you` is the side the human plays ("w" or "b").

import type { Chess } from "chess.js";

export type GameEnd = { title: string; detail: string; winner: "you" | "twin" | "draw" };

export function gameEnd(chess: Chess, you: "w" | "b"): GameEnd | null {
  if (chess.isCheckmate()) {
    const youLost = chess.turn() === you; // the side to move is the one checkmated
    return youLost
      ? { title: "Checkmate. Your twin wins.", detail: "Your king is attacked and has no way out.", winner: "twin" }
      : { title: "Checkmate. You beat your twin!", detail: "Its king is attacked and has no way out.", winner: "you" };
  }
  if (chess.isStalemate()) {
    return {
      title: "Draw by stalemate",
      detail: "The side to move has no legal move but isn't in check, so it's a draw.",
      winner: "draw",
    };
  }
  if (chess.isThreefoldRepetition()) {
    return { title: "Draw by repetition", detail: "The same position came up three times.", winner: "draw" };
  }
  if (chess.isInsufficientMaterial()) {
    return {
      title: "Draw: not enough pieces",
      detail: "Neither side has enough pieces left to checkmate.",
      winner: "draw",
    };
  }
  if (chess.isDrawByFiftyMoves()) {
    return {
      title: "Draw by the 50-move rule",
      detail: "50 moves each passed with no capture and no pawn move.",
      winner: "draw",
    };
  }
  return null;
}

/** The game end when you press Resign (twice). */
export function resigned(): GameEnd {
  return { title: "You resigned. Your twin wins.", detail: "Let's see where the game turned.", winner: "twin" };
}
