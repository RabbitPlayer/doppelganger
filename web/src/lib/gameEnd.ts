// How a game ended, in plain words. `you` is the side the human plays ("w" or "b").

import type { Chess } from "chess.js";

import type { Translate } from "./i18n";

export type GameEnd = { title: string; detail: string; winner: "you" | "twin" | "draw" };

export function gameEnd(chess: Chess, you: "w" | "b", t: Translate): GameEnd | null {
  if (chess.isCheckmate()) {
    const youLost = chess.turn() === you; // the side to move is the one checkmated
    return youLost
      ? {
          title: t("Checkmate. Your twin wins.", "Мат. Победил двойник."),
          detail: t("Your king is attacked and has no way out.", "Твой король под шахом, и спасения нет."),
          winner: "twin",
        }
      : {
          title: t("Checkmate. You beat your twin!", "Мат. Победа над двойником!"),
          detail: t("Its king is attacked and has no way out.", "Его король под шахом, и спасения нет."),
          winner: "you",
        };
  }
  if (chess.isStalemate()) {
    return {
      title: t("Draw by stalemate", "Ничья: пат"),
      detail: t(
        "The side to move has no legal move but isn't in check, so it's a draw.",
        "Ходить нечем, но и шаха нет, поэтому это ничья.",
      ),
      winner: "draw",
    };
  }
  if (chess.isThreefoldRepetition()) {
    return {
      title: t("Draw by repetition", "Ничья: повторение ходов"),
      detail: t("The same position came up three times.", "Одна и та же позиция повторилась три раза."),
      winner: "draw",
    };
  }
  if (chess.isInsufficientMaterial()) {
    return {
      title: t("Draw: not enough pieces", "Ничья: мало фигур"),
      detail: t("Neither side has enough pieces left to checkmate.", "Ни у кого не осталось фигур, чтобы поставить мат."),
      winner: "draw",
    };
  }
  if (chess.isDrawByFiftyMoves()) {
    return {
      title: t("Draw by the 50-move rule", "Ничья: правило 50 ходов"),
      detail: t(
        "50 moves each passed with no capture and no pawn move.",
        "50 ходов подряд никто ничего не взял и не пошёл пешкой.",
      ),
      winner: "draw",
    };
  }
  return null;
}

/** The game end when you press Resign (twice). */
export function resigned(t: Translate): GameEnd {
  return {
    title: t("You resigned. Your twin wins.", "Ты сдаёшься. Победил двойник."),
    detail: t("Let's see where the game turned.", "Посмотрим, где партия повернулась."),
    winner: "twin",
  };
}
