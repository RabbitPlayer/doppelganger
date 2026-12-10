"use client";

import { Chess, DEFAULT_POSITION, type Square } from "chess.js";
import { useMemo, useRef, useState } from "react";
import {
  Chessboard,
  defaultBoardStyle,
  type PieceDropHandlerArgs,
  type PieceHandlerArgs,
  type SquareHandlerArgs,
} from "react-chessboard";

import { type GameEnd, gameEnd } from "@/lib/gameEnd";
import type { LevelKey, TwinInfo, TwinMove } from "@/lib/twin";

import { MoveList, type PlayedMove } from "./MoveList";
import { MoveMatch } from "./MoveMatch";
import { SourceBadge } from "./SourceBadge";

type Side = "w" | "b";
type ColorChoice = "white" | "black" | "random";
type Running = { speed: string; level: LevelKey; you: Side };

const TWIN_PAUSE_MS = 450; // the twin answers in ~20 ms; a short pause feels more like a person

const PROMOTION_PIECES = [
  { piece: "q", name: "Queen", white: "♕", black: "♛" },
  { piece: "r", name: "Rook", white: "♖", black: "♜" },
  { piece: "b", name: "Bishop", white: "♗", black: "♝" },
  { piece: "n", name: "Knight", white: "♘", black: "♞" },
] as const;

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

// Helpers outside the component: they're only used when you click or move, never while drawing.
function wait(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
function millisecondsSince(start: number) {
  return performance.now() - start;
}
function now() {
  return performance.now();
}
function pickSide(choice: ColorChoice): Side {
  if (choice === "random") return Math.random() < 0.5 ? "w" : "b";
  return choice === "white" ? "w" : "b";
}

export function TwinGame({ info }: { info: TwinInfo }) {
  const { platform, username } = info.player;

  // Settings for the next game.
  const [speed, setSpeed] = useState(info.default_speed);
  const [colorChoice, setColorChoice] = useState<ColorChoice>("white");
  const [level, setLevel] = useState<LevelKey>("twin");

  // The game in progress. The Chess object keeps the full history (needed for draw by repetition).
  const chessRef = useRef(new Chess());
  const gameId = useRef(0);
  const [running, setRunning] = useState<Running | null>(null);
  const [fen, setFen] = useState(DEFAULT_POSITION);
  const [moves, setMoves] = useState<PlayedMove[]>([]);
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [end, setEnd] = useState<GameEnd | null>(null);
  const [selected, setSelected] = useState<Square | null>(null);
  const [promotion, setPromotion] = useState<{ from: Square; to: Square } | null>(null);

  const speedInfo = info.speeds.find((s) => s.speed === speed) ?? info.speeds[0];
  const levelInfo = speedInfo.levels.find((l) => l.key === level) ?? speedInfo.levels[0];
  const view = useMemo(() => new Chess(fen), [fen]); // for drawing only
  const you = running?.you ?? "w";
  const yourTurn = running !== null && end === null && !thinking && view.turn() === you;

  async function askTwin(id: number, game: Running) {
    setThinking(true);
    setError(null);
    const started = now();
    try {
      const history = chessRef.current.history({ verbose: true }).map((m) => m.lan);
      const response = await fetch(`/api/twin/${platform}/${encodeURIComponent(username)}/move`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ speed: game.speed, level: game.level, moves: history }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "The twin couldn't choose a move.");
      await wait(Math.max(0, TWIN_PAUSE_MS - millisecondsSince(started)));
      if (id !== gameId.current) return; // a new game was started meanwhile
      const twin = data as TwinMove;
      const move = chessRef.current.move({
        from: twin.uci.slice(0, 2),
        to: twin.uci.slice(2, 4),
        promotion: twin.uci.slice(4) || undefined,
      });
      setMoves((prev) => [...prev, { san: move.san, uci: move.lan, by: "twin", source: twin.source, detail: twin.detail }]);
      setFen(chessRef.current.fen());
      setEnd(gameEnd(chessRef.current, game.you));
    } catch (err) {
      if (id === gameId.current) setError(err instanceof Error ? err.message : "The twin couldn't choose a move.");
    } finally {
      if (id === gameId.current) setThinking(false);
    }
  }

  function newGame() {
    gameId.current += 1;
    chessRef.current = new Chess();
    const side = pickSide(colorChoice);
    const game = { speed, level, you: side };
    setRunning(game);
    setFen(chessRef.current.fen());
    setMoves([]);
    setEnd(null);
    setError(null);
    setThinking(false);
    setSelected(null);
    setPromotion(null);
    if (side === "b") void askTwin(gameId.current, game);
  }

  function play(from: Square, to: Square, promotionPiece?: string): boolean {
    if (!running || !yourTurn) return false;
    const chess = chessRef.current;
    const legal = chess.moves({ square: from, verbose: true }).filter((m) => m.to === to);
    if (legal.length === 0) return false;
    if (!promotionPiece && legal.some((m) => m.promotion)) {
      setPromotion({ from, to }); // ask which piece first
      return false;
    }
    const move = chess.move({ from, to, promotion: promotionPiece });
    setMoves((prev) => [...prev, { san: move.san, uci: move.lan, by: "you" }]);
    setFen(chess.fen());
    setSelected(null);
    setPromotion(null);
    const over = gameEnd(chess, running.you);
    setEnd(over);
    if (!over) void askTwin(gameId.current, running);
    return true;
  }

  // Drag and drop
  function onPieceDrop({ sourceSquare, targetSquare }: PieceDropHandlerArgs) {
    if (!targetSquare) return false;
    return play(sourceSquare as Square, targetSquare as Square);
  }
  function canDragPiece({ piece }: PieceHandlerArgs) {
    return yourTurn && piece.pieceType[0] === you;
  }

  // Tap a piece, then tap where it should go (easier on phones)
  function onSquareClick({ piece, square }: SquareHandlerArgs) {
    if (!yourTurn) return;
    const sq = square as Square;
    if (selected && selected !== sq && play(selected, sq)) return;
    if (piece && piece.pieceType[0] === you && sq !== selected) setSelected(sq);
    else setSelected(null);
  }

  const squareStyles = useMemo(() => {
    const styles: Record<string, React.CSSProperties> = {};
    const last = moves.at(-1);
    if (last) {
      styles[last.uci.slice(0, 2)] = LAST_MOVE;
      styles[last.uci.slice(2, 4)] = LAST_MOVE;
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
  }, [moves, view, selected]);

  const lastTwinMove = [...moves].reverse().find((m) => m.by === "twin");
  const status = !running
    ? "Press Start game, or change the settings first."
    : end
      ? end.title
      : thinking
        ? "Your twin is thinking…"
        : view.inCheck()
          ? "Check! Your move."
          : "Your move.";

  return (
    <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,560px)_minmax(0,1fr)]">
      {/* Board */}
      <div className="min-w-0">
        <div className="relative w-full max-w-[560px]">
          <Chessboard
            options={{
              id: "twin-board",
              position: fen,
              boardOrientation: you === "w" ? "white" : "black",
              onPieceDrop,
              canDragPiece,
              onSquareClick,
              squareStyles,
              allowDragging: yourTurn,
              animationDurationInMs: 180,
              lightSquareStyle: { backgroundColor: LIGHT },
              darkSquareStyle: { backgroundColor: DARK },
              lightSquareNotationStyle: { color: DARK, fontWeight: 600 },
              darkSquareNotationStyle: { color: LIGHT, fontWeight: 600 },
              boardStyle: { ...BOARD_STYLE },
            }}
          />
          {promotion && (
            <div className="absolute inset-0 flex items-center justify-center rounded-[10px] bg-ink/55">
              <div className="rounded-xl bg-paper p-4 text-center shadow-xl">
                <p className="font-semibold">Promote your pawn to:</p>
                <div className="mt-3 flex gap-2">
                  {PROMOTION_PIECES.map((p) => (
                    <button
                      key={p.piece}
                      type="button"
                      onClick={() => play(promotion.from, promotion.to, p.piece)}
                      className="flex h-16 w-16 flex-col items-center justify-center rounded-lg border-2 border-ink/20 hover:border-ink"
                    >
                      <span className="text-3xl leading-none" aria-hidden="true">
                        {you === "w" ? p.white : p.black}
                      </span>
                      <span className="text-xs">{p.name}</span>
                    </button>
                  ))}
                </div>
                <button type="button" onClick={() => setPromotion(null)} className="mt-3 text-sm text-muted underline">
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="mt-4 max-w-[560px] space-y-2" aria-live="polite">
          <p className={`font-display text-xl font-bold ${end ? "text-2xl" : ""}`}>{status}</p>
          {end && <p className="text-ink/80">{end.detail}</p>}
          {(!running || end) && (
            <button
              type="button"
              onClick={newGame}
              className="rounded-lg bg-ink px-6 py-3 font-semibold text-paper hover:bg-ink/90 lg:hidden"
            >
              {running ? "New game" : "Start game"}
            </button>
          )}
          {lastTwinMove?.source && !end && (
            <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-ink/80">
              <span>
                Your twin played <strong className="text-ink">{lastTwinMove.san}</strong>
              </span>
              <SourceBadge source={lastTwinMove.source} />
              <span>{lastTwinMove.detail}</span>
            </p>
          )}
          {error && (
            <div className="rounded-lg border-2 border-loss/40 bg-loss/5 p-3 text-sm">
              <p>{error}</p>
              {running && (
                <button
                  type="button"
                  onClick={() => void askTwin(gameId.current, running)}
                  className="mt-2 font-semibold underline"
                >
                  Try again
                </button>
              )}
            </div>
          )}
        </div>

        <div className="mt-6 max-w-[560px]">
          <MoveMatch platform={platform} username={username} initial={info.quality} />
        </div>
      </div>

      {/* Settings and moves */}
      <div className="min-w-0 space-y-7">
        <section>
          <h2 className="font-display text-xl font-bold">Time control</h2>
          <p className="text-sm text-ink/80">
            There&apos;s no clock. This picks which of your games and which rating your twin copies.
          </p>
          <Choices
            value={speed}
            onChange={setSpeed}
            options={info.speeds.map((s) => ({ value: s.speed, label: `${s.label} ${s.rating}` }))}
          />
          {speedInfo.book_uses_all_games && (
            <p className="mt-2 text-sm text-ink/80">
              You have only {speedInfo.games} {speedInfo.label.toLowerCase()}{" "}
              {speedInfo.games === 1 ? "game" : "games"}, so your twin&apos;s openings come from all {info.games} of
              your games.
            </p>
          )}
        </section>

        <section>
          <h2 className="font-display text-xl font-bold">Level</h2>
          <p className="text-sm text-ink/80">
            {info.safety_check
              ? "Twin plays at your rating, mistakes included. +100 and +200 open like you, then play like a stronger player, and a quick safety check by a chess engine stops them from playing blunders (+100) or mistakes and blunders (+200)."
              : "Twin plays at your rating. +100 and +200 are stronger versions of you: same openings, stronger moves."}
          </p>
          <Choices
            value={level}
            onChange={(v) => setLevel(v as LevelKey)}
            options={speedInfo.levels.map((l) => ({ value: l.key, label: `${l.name} · ${l.elo}` }))}
          />
          {levelInfo.same_as && (
            <p className="mt-2 text-sm text-ink/80">
              Maia-2 groups all players {levelInfo.maia_group === "2000+" ? "rated 2000 and up" : "rated under 1100"}{" "}
              together, so this level picks moves like{" "}
              {speedInfo.levels.find((l) => l.key === levelInfo.same_as)?.name}
              {info.safety_check ? ": only its safety check makes it stronger." : "."}
            </p>
          )}
        </section>

        <section>
          <h2 className="font-display text-xl font-bold">Your colour</h2>
          <Choices
            value={colorChoice}
            onChange={(v) => setColorChoice(v as ColorChoice)}
            options={[
              { value: "white", label: "White" },
              { value: "black", label: "Black" },
              { value: "random", label: "Random" },
            ]}
          />
        </section>

        <div>
          <button
            type="button"
            onClick={newGame}
            className="rounded-lg bg-ink px-6 py-3 font-semibold text-paper hover:bg-ink/90"
          >
            {running ? "New game" : "Start game"}
          </button>
          {running && !end && (
            <p className="mt-2 text-sm text-muted">Starting a new game ends this one. New settings apply to the next game.</p>
          )}
        </div>

        <section>
          <h2 className="font-display text-xl font-bold">Moves</h2>
          <p className="mb-2 text-sm text-ink/80">
            Every twin move is labelled: <SourceBadge source="book" /> means you played this move yourself in this
            position; <SourceBadge source="maia" /> means Maia-2, an AI trained on millions of human games, picked a
            move a player of your rating would make.
          </p>
          <MoveList moves={moves} />
        </section>
      </div>
    </div>
  );
}

/** A row of toggle buttons (like radio buttons). */
function Choices({
  value,
  onChange,
  options,
}: {
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <div className="mt-2 flex flex-wrap gap-2">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={o.value === value}
          onClick={() => onChange(o.value)}
          className={`rounded-lg border-2 px-3 py-1.5 text-sm font-semibold ${
            o.value === value ? "border-ink bg-ink text-paper" : "border-ink/20 hover:border-ink"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
