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

const PROMOTION_PIECES: { piece: string; name: Words }[] = [
  { piece: "q", name: ["Queen", "Ферзь"] },
  { piece: "r", name: ["Rook", "Ладья"] },
  { piece: "b", name: ["Bishop", "Слон"] },
  { piece: "n", name: ["Knight", "Конь"] },
];

// The pieces and all board colours come from the chosen look (app/looks.css), so changing it needs no new drawing here.
const PIECES = Object.fromEntries(
  [..."wb"].flatMap((side) =>
    [..."KQRBNP"].map((piece) => {
      const name = side + piece;
      const Piece = () => <span className="piece" data-p={name} />;
      return [name, Piece];
    }),
  ),
);
const MOVE_MS = 240; // shorter than the twin's pause (TwinGame), so its answer never cuts your move off

// Keep the library's board layout (it's a grid that fills the width) and add rounded corners and a shadow.
const BOARD_STYLE = {
  ...defaultBoardStyle(8),
  borderRadius: "10px",
  boxShadow: "var(--board-shadow)",
};
const TEXTURE = { backgroundImage: "var(--board-texture, none)", boxShadow: "var(--board-line, none)" };
// The last move: a tint on the square it left, a stronger one and a frame on the square it reached.
const LAST_FROM = { background: "var(--board-from)" };
const LAST_TO = { background: "var(--board-to)", boxShadow: "inset 0 0 0 0.6cqw var(--board-ring)" };
const SELECTED = { background: "var(--board-selected)" };
const CHECK = { background: "radial-gradient(circle, var(--board-check) 25%, transparent 78%)" };
const TARGET = "radial-gradient(circle, var(--board-dot) 22%, transparent 24%)";
const CAPTURE_TARGET = "radial-gradient(circle, transparent 58%, var(--board-dot) 60%)";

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
  function onSquareClick({ square }: SquareHandlerArgs) {
    if (!canMove) return;
    const sq = square as Square;
    if (selected && selected !== sq && tryMove(selected, sq)) return;
    // Ask our own position, not the board library: while pieces glide, it still has the old one and the tap got lost.
    if (view.get(sq)?.color === you && sq !== selected) setSelection({ fen, square: sq });
    else setSelection(null);
  }

  const squareStyles = useMemo(() => {
    const styles: Record<string, React.CSSProperties> = {};
    if (lastMove) {
      styles[lastMove.slice(0, 2)] = LAST_FROM;
      styles[lastMove.slice(2, 4)] = LAST_TO;
    }
    if (view.inCheck()) {
      const king = view
        .board()
        .flat()
        .find((p) => p && p.type === "k" && p.color === view.turn());
      if (king) styles[king.square] = { ...styles[king.square], ...CHECK };
    }
    if (selected) {
      styles[selected] = SELECTED;
      for (const m of view.moves({ square: selected, verbose: true })) {
        const mark = m.captured ? CAPTURE_TARGET : TARGET;
        const under = styles[m.to]?.background; // the last move stays visible under the mark
        styles[m.to] = { ...styles[m.to], background: under ? `${mark}, linear-gradient(${under}, ${under})` : mark };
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
          pieces: PIECES,
          position: fen,
          boardOrientation: orientation,
          onPieceDrop,
          canDragPiece,
          onSquareClick,
          squareStyles,
          arrows: arrows ?? [],
          allowDragging: canMove,
          animationDurationInMs: MOVE_MS,
          lightSquareStyle: { backgroundColor: "var(--board-light)", ...TEXTURE },
          darkSquareStyle: { backgroundColor: "var(--board-dark)", ...TEXTURE },
          lightSquareNotationStyle: { color: "var(--board-label-on-light)", fontWeight: 600 },
          darkSquareNotationStyle: { color: "var(--board-label-on-dark)", fontWeight: 600 },
          boardStyle: { ...BOARD_STYLE },
        }}
      />
      {ratings.map((r) => (
        <BoardRating key={r.square} square={r.square} label={r.label} flipped={orientation === "black"} />
      ))}
      {promotion && (
        <div className="absolute inset-0 flex items-center justify-center rounded-[10px] bg-veil/55">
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
                  style={{ background: "var(--board-dark)" }}
                >
                  <span className="size-[min(2.5rem,13cqw)]" aria-hidden="true">
                    <span className="piece" data-p={you + p.piece.toUpperCase()} />
                  </span>
                  <span className="hidden text-xs text-[var(--board-label-on-dark)] @min-[320px]:block" aria-hidden="true">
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
