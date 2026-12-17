"use client";

import { Chess, DEFAULT_POSITION, type Square } from "chess.js";
import { useMemo, useRef, useState } from "react";

import { type GameEnd, gameEnd, resigned } from "@/lib/gameEnd";
import type { LevelKey, TwinInfo, TwinMove } from "@/lib/twin";

import { GameReview } from "./GameReview";
import { MoveList, type PlayedMove } from "./MoveList";
import { MoveMatch } from "./MoveMatch";
import { PlayBoard } from "./PlayBoard";
import { SourceBadge } from "./SourceBadge";

type Side = "w" | "b";
type ColorChoice = "white" | "black" | "random";
type Running = { speed: string; level: LevelKey; you: Side };

const TWIN_PAUSE_MS = 450; // the twin answers in ~20 ms; a short pause feels more like a person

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
function scrollToTop(element: HTMLElement | null) {
  if (!element) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  window.scrollTo({ top: element.getBoundingClientRect().top + window.scrollY - 12, behavior: reduce ? "auto" : "smooth" });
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
  const [token, setToken] = useState<string | null>(null); // the server's stamp from the twin's last move
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [end, setEnd] = useState<GameEnd | null>(null);
  const [round, setRound] = useState(0); // a new number for every game (and every "play on"): resets the review
  const [fromPly, setFromPly] = useState(0); // after "play on": where the new part of the game starts
  const [resignAsk, setResignAsk] = useState(false); // Resign needs a second tap
  const resignTimer = useRef<ReturnType<typeof setTimeout> | null>(null); // only the newest ask may time out
  const boardBox = useRef<HTMLDivElement>(null);

  const speedInfo = info.speeds.find((s) => s.speed === speed) ?? info.speeds[0];
  const levelInfo = speedInfo.levels.find((l) => l.key === level) ?? speedInfo.levels[0];
  const view = useMemo(() => new Chess(fen), [fen]); // for drawing only
  const you = running?.you ?? "w";
  const yourTurn = running !== null && end === null && !thinking && view.turn() === you;

  async function askTwin(id: number, game: Running, lastToken: string | null) {
    setThinking(true);
    setError(null);
    const started = now();
    try {
      const history = chessRef.current.history({ verbose: true }).map((m) => m.lan);
      const response = await fetch(`/api/twin/${platform}/${encodeURIComponent(username)}/move`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ speed: game.speed, level: game.level, moves: history, token: lastToken }),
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
      setToken(twin.token);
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
    setToken(null);
    setEnd(null);
    setError(null);
    setThinking(false);
    setFromPly(0);
    setResignAsk(false);
    setRound((n) => n + 1);
    if (side === "b") void askTwin(gameId.current, game, null);
  }

  function resign() {
    if (resignTimer.current) clearTimeout(resignTimer.current); // an older ask's timer must not cancel this one
    if (!resignAsk) {
      setResignAsk(true);
      resignTimer.current = setTimeout(() => setResignAsk(false), 3000);
      return;
    }
    gameId.current += 1; // ignore a twin move that's still on its way
    setThinking(false);
    setResignAsk(false);
    setEnd(resigned());
  }

  /** "Play on from here" in the review: the game again up to a moment, you to move, same settings. */
  function playOn(ply: number, playOnToken: string) {
    if (!running) return;
    gameId.current += 1;
    const chess = new Chess();
    const prefix = moves.slice(0, ply);
    for (const m of prefix) {
      chess.move({ from: m.uci.slice(0, 2), to: m.uci.slice(2, 4), promotion: m.uci.slice(4) || undefined });
    }
    chessRef.current = chess;
    setFen(chess.fen());
    setMoves(prefix);
    setToken(playOnToken);
    setEnd(null);
    setError(null);
    setThinking(false);
    setFromPly(ply);
    setResignAsk(false);
    setRound((n) => n + 1);
    scrollToTop(boardBox.current); // the one time the page moves on its own: you asked to go back to the board
  }

  // The board only calls this for a legal, complete move (it asks about promotions itself).
  function play(from: Square, to: Square, promotionPiece?: string) {
    if (!running || !yourTurn) return;
    const chess = chessRef.current;
    const move = chess.move({ from, to, promotion: promotionPiece });
    setMoves((prev) => [...prev, { san: move.san, uci: move.lan, by: "you" }]);
    setFen(chess.fen());
    const over = gameEnd(chess, running.you);
    setEnd(over);
    if (!over) void askTwin(gameId.current, running, token);
  }

  const lastTwinMove = [...moves].reverse().find((m) => m.by === "twin");
  const status = !running
    ? "Press Start game, or change the settings first."
    : end
      ? end.title
      : thinking
        ? "Your twin is thinking…"
        : view.inCheck()
          ? "Check! Your move."
          : fromPly > 0 && moves.length === fromPly
            ? `Playing on from move ${Math.floor(fromPly / 2) + 1}. Your move.`
            : "Your move.";

  return (
    <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,560px)_minmax(0,1fr)]">
      {/* Board */}
      <div className="min-w-0">
        <div ref={boardBox} className="w-full max-w-[560px]">
          <PlayBoard
            id="twin-board"
            fen={fen}
            orientation={you === "w" ? "white" : "black"}
            you={you}
            canMove={yourTurn}
            onMove={play}
            lastMove={moves.at(-1)?.uci}
          />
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
          {running && !end && (
            <button
              type="button"
              onClick={resign}
              aria-pressed={resignAsk}
              className={`rounded-lg border-2 px-3 py-1.5 text-sm font-semibold ${
                resignAsk ? "border-loss bg-loss text-paper" : "border-ink/20 hover:border-ink"
              }`}
            >
              {resignAsk ? "Tap again to resign" : "Resign"}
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
                  onClick={() => void askTwin(gameId.current, running, token)}
                  className="mt-2 font-semibold underline"
                >
                  Try again
                </button>
              )}
            </div>
          )}
        </div>

        {running && end && (
          <div className="max-w-[560px]">
            <GameReview
              key={round}
              platform={platform}
              username={username}
              speed={running.speed}
              you={running.you}
              game={moves.map((m) => m.uci).join(" ")}
              fromPly={fromPly}
              token={token}
              onPlayOn={playOn}
            />
          </div>
        )}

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
          {(levelInfo.beginner_chance ?? 0) > 0 && (
            <p className="mt-2 text-sm text-ink/80">
              Maia-2 has one group for all players rated under 1100, and on its own it makes about as many mistakes
              as a Chess.com player rated 800. To play more like {levelInfo.elo}, this level picks one of
              Maia-2&apos;s weaker ideas on purpose in about 1 of every{" "}
              {Math.round(1 / (levelInfo.beginner_chance ?? 1))} moves, like players at that rating do
              {levelInfo.key === "twin" ? "." : " (its safety check lets these through)."}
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
