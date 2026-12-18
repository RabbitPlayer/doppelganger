"use client";

import { Chess, type Square } from "chess.js";
import { useMemo, useState } from "react";
import {
  type Arrow,
  Chessboard,
  defaultBoardStyle,
  type PieceDropHandlerArgs,
  type PieceHandlerArgs,
  type SquareHandlerArgs,
} from "react-chessboard";

import type { Words } from "@/lib/i18n";
import type { RatingLabel } from "@/lib/ratings";

import { useT } from "../Language";
import { BoardRating } from "./RatingMark";

const PROMOTION_PIECES: { piece: string; name: Words; white: string; black: string }[] = [
  { piece: "q", name: ["Queen", "Ферзь"], white: "♕", black: "♛" },
  { piece: "r", name: ["Rook", "Ладья"], white: "♖", black: "♜" },
  { piece: "b", name: ["Bishop", "Слон"], white: "♗", black: "♝" },
  { piece: "n", name: ["Knight", "Конь"], white: "♘", black: "♞" },
];

// Keep the library's board layout (it's a grid that fills the width) and add rounded corners and a shadow.
const BOARD_STYLE = {
  ...defaultBoardStyle(8),
  borderRadius: "10px",
  boxShadow: "0 12px 32px -12px rgba(27,42,65,0.45)",
};
const LIGHT = "#dfe5ec";
const DARK = "#8197b1";
const LAST_MOVE = { background: "rgba(37, 99, 201, 0.28)" };
const SELECTED = { background: "rgba(37, 99, 201, 0.45)" };
const CHECK = { background: "radial-gradient(circle, rgba(217, 72, 15, 0.75) 0%, rgba(217, 72, 15, 0.25) 60%, transparent 75%)" };
const TARGET = { background: "radial-gradient(circle, rgba(27, 42, 65, 0.3) 22%, transparent 24%)" };
const CAPTURE_TARGET = { background: "radial-gradient(circle, transparent 58%, rgba(27, 42, 65, 0.3) 60%)" };

type Props = {
  id: string; // squares get ids like `${id}-square-e4` (the browser check taps them)
  fen: string;
  orientation: "white" | "black";
  you: "w" | "b"; // the side you move
  canMove: boolean;
  onMove: (from: Square, to: Square, promotion?: string) => void; // only called for a legal, complete move
  lastMove?: string; // UCI, highlighted
  arrows?: Arrow[];
  ratings?: { square: string; label: RatingLabel }[]; // move ratings shown on these squares
};

/** A chessboard you can play on by tapping (piece, then square) or dragging, with a promotion picker. */
export function PlayBoard({ id, fen, orientation, you, canMove, onMove, lastMove, arrows, ratings = [] }: Props) {
  const t = useT();
  // Selection and the promotion question belong to one position: a new position clears them.
  const [selection, setSelection] = useState<{ fen: string; square: Square } | null>(null);
  const [promotionAsk, setPromotionAsk] = useState<{ fen: string; from: Square; to: Square } | null>(null);
  const view = useMemo(() => new Chess(fen), [fen]);
  const selected = canMove && selection?.fen === fen ? selection.square : null;
  const promotion = canMove && promotionAsk?.fen === fen ? promotionAsk : null;

  function tryMove(from: Square, to: Square, promotionPiece?: string): boolean {
    if (!canMove) return false;
    const legal = view.moves({ square: from, verbose: true }).filter((m) => m.to === to);
    if (legal.length === 0) return false;
    if (!promotionPiece && legal.some((m) => m.promotion)) {
      setPromotionAsk({ fen, from, to }); // ask which piece first
      return false;
    }
    setSelection(null);
    setPromotionAsk(null);
    onMove(from, to, promotionPiece);
    return true;
  }

  // Drag and drop
  function onPieceDrop({ sourceSquare, targetSquare }: PieceDropHandlerArgs) {
    if (!targetSquare) return false;
    return tryMove(sourceSquare as Square, targetSquare as Square);
  }
  function canDragPiece({ piece }: PieceHandlerArgs) {
    return canMove && piece.pieceType[0] === you;
  }

  // Tap a piece, then tap where it should go (easier on phones)
  function onSquareClick({ piece, square }: SquareHandlerArgs) {
    if (!canMove) return;
    const sq = square as Square;
    if (selected && selected !== sq && tryMove(selected, sq)) return;
    if (piece && piece.pieceType[0] === you && sq !== selected) setSelection({ fen, square: sq });
    else setSelection(null);
  }

  const squareStyles = useMemo(() => {
    const styles: Record<string, React.CSSProperties> = {};
    if (lastMove) {
      styles[lastMove.slice(0, 2)] = LAST_MOVE;
      styles[lastMove.slice(2, 4)] = LAST_MOVE;
    }
    if (view.inCheck()) {
      const king = view
        .board()
        .flat()
        .find((p) => p && p.type === "k" && p.color === view.turn());
      if (king) styles[king.square] = CHECK;
    }
    if (selected) {
      styles[selected] = SELECTED;
      for (const m of view.moves({ square: selected, verbose: true })) {
        styles[m.to] = m.captured ? CAPTURE_TARGET : TARGET;
      }
    }
    return styles;
  }, [lastMove, view, selected]);

  return (
    // @container: the promotion picker sizes itself to the board (cqw = 1% of the board's width), so it also
    // fits the small boards on review cards.
    <div className="@container relative w-full">
      <Chessboard
        options={{
          id,
          position: fen,
          boardOrientation: orientation,
          onPieceDrop,
          canDragPiece,
          onSquareClick,
          squareStyles,
          arrows: arrows ?? [],
          allowDragging: canMove,
          animationDurationInMs: 180,
          lightSquareStyle: { backgroundColor: LIGHT },
          darkSquareStyle: { backgroundColor: DARK },
          lightSquareNotationStyle: { color: DARK, fontWeight: 600 },
          darkSquareNotationStyle: { color: LIGHT, fontWeight: 600 },
          boardStyle: { ...BOARD_STYLE },
        }}
      />
      {ratings.map((r) => (
        <BoardRating key={r.square} square={r.square} label={r.label} flipped={orientation === "black"} />
      ))}
      {promotion && (
        <div className="absolute inset-0 flex items-center justify-center rounded-[10px] bg-ink/55">
          <div className="rounded-xl bg-paper p-[min(1rem,3cqw)] text-center shadow-xl">
            <p className="text-sm font-semibold @min-[320px]:text-base">{t("Promote your pawn to:", "Превратить пешку:")}</p>
            <div className="mt-[min(0.75rem,2cqw)] flex gap-[min(0.5rem,1.5cqw)]">
              {PROMOTION_PIECES.map((p) => (
                <button
                  key={p.piece}
                  type="button"
                  onClick={() => tryMove(promotion.from, promotion.to, p.piece)}
                  aria-label={t(...p.name)}
                  className="flex size-[min(4rem,18cqw)] flex-col items-center justify-center rounded-lg border-2 border-ink/20 hover:border-ink"
                >
                  <span className="text-[min(1.875rem,10cqw)] leading-none" aria-hidden="true">
                    {you === "w" ? p.white : p.black}
                  </span>
                  <span className="hidden text-xs @min-[320px]:block" aria-hidden="true">
                    {t(...p.name)}
                  </span>
                </button>
              ))}
            </div>
            <button type="button" onClick={() => setPromotionAsk(null)} className="mt-[min(0.75rem,2cqw)] text-sm text-muted underline">
              {t("Cancel", "Отмена")}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
