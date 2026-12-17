"use client";

import { Chess, type Square } from "chess.js";
import { useState } from "react";

import { type Moment, pawns, type TryResult } from "@/lib/review";

import { PlayBoard } from "./PlayBoard";

const YOURS = "#D9480F"; // loss colour: your move
const BETTER = "#2563C9"; // win colour: Twin +200's move

type Mode =
  | { kind: "summary" }
  | { kind: "trying" }
  | { kind: "checking"; fen: string; uci: string }
  | { kind: "result"; fen: string; uci: string; result: TryResult }
  | { kind: "reveal" };

type Props = {
  moment: Moment;
  index: number; // 1, 2, 3
  platform: string;
  username: string;
  you: "w" | "b";
  onPlayOn: (ply: number, playOnToken: string) => void;
};

function arrow(uci: string, color: string) {
  return { startSquare: uci.slice(0, 2), endSquare: uci.slice(2, 4), color };
}

/** One moment of the review: the position, your move vs Twin +200's, what it cost, and a puzzle to try again. */
export function MomentCard({ moment, index, platform, username, you, onPlayOn }: Props) {
  const [mode, setMode] = useState<Mode>({ kind: "summary" });
  const [error, setError] = useState<string | null>(null);
  const { played, better } = moment;

  async function tryMove(from: Square, to: Square, promotion?: string) {
    const uci = `${from}${to}${promotion ?? ""}`;
    const board = new Chess(moment.fen);
    board.move({ from, to, promotion });
    const fen = board.fen();
    setMode({ kind: "checking", fen, uci });
    setError(null);
    try {
      const response = await fetch(`/api/twin/${platform}/${encodeURIComponent(username)}/review/try`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fen: moment.fen, move: uci, played: played.uci, token: moment.try_token }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Couldn't check that move.");
      setMode({ kind: "result", fen, uci, result: data as TryResult });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't check that move.");
      setMode({ kind: "trying" });
    }
  }

  const boardFen = mode.kind === "checking" || mode.kind === "result" ? mode.fen : moment.fen;
  const arrows =
    mode.kind === "summary"
      ? [arrow(played.uci, YOURS), arrow(better.uci, BETTER)]
      : mode.kind === "reveal"
        ? [arrow(better.uci, BETTER)]
        : [];
  const lastMove = mode.kind === "checking" || mode.kind === "result" ? mode.uci : undefined;
  const verdictColor =
    mode.kind === "result"
      ? mode.result.verdict === "good"
        ? "text-win"
        : mode.result.verdict === "mistake"
          ? "text-loss"
          : "text-ink"
      : "";

  return (
    <li id={`moment-${index}`} data-fen={moment.fen} data-played={played.uci} className="rounded-xl bg-white p-4 shadow-[0_1px_0_rgba(27,42,65,0.06)] sm:p-5">
      <h3 className="font-display text-xl font-bold">Move {moment.move_number}</h3>
      <div className="mt-3 grid gap-4 sm:grid-cols-[200px_minmax(0,1fr)]">
        <div className="w-full max-w-[320px]">
          <PlayBoard
            id={`moment-${index}-board`}
            fen={boardFen}
            orientation={you === "w" ? "white" : "black"}
            you={you}
            canMove={mode.kind === "trying"}
            onMove={(from, to, promotion) => void tryMove(from, to, promotion)}
            lastMove={lastMove}
            arrows={arrows}
          />
        </div>

        <div className="min-w-0 space-y-3 text-sm">
          <p className="space-y-1">
            <span className="flex items-center gap-2">
              <span className="inline-block h-2.5 w-2.5 shrink-0 rounded-full bg-loss" aria-hidden="true" />
              <span>
                You played <strong>{played.san}</strong>
              </span>
            </span>
            <span className="flex items-center gap-2">
              <span className="inline-block h-2.5 w-2.5 shrink-0 rounded-full bg-win" aria-hidden="true" />
              <span>
                {mode.kind === "trying" || mode.kind === "checking" || mode.kind === "result" ? (
                  "Twin +200 would play something else"
                ) : (
                  <>
                    Twin +200 would play <strong>{better.san}</strong>
                  </>
                )}
              </span>
            </span>
          </p>

          <p className="text-base leading-snug font-medium">{moment.explanation}</p>

          <Chances before={moment.win_before} after={played.win} better={better.win} />
          <p className="text-xs text-muted">
            Winning chances come from a chess engine&apos;s score: how often a player in your spot would win. Engine
            score in pawns (+ is good for you, − is good for your twin): {pawns(moment.cp_before)} before, {pawns(played.cp)} after your move,{" "}
            {pawns(better.cp)} after Twin +200&apos;s.
          </p>

          <div aria-live="polite" className="space-y-2">
            {mode.kind === "trying" && (
              <p className="font-semibold">Your turn: find a better move than {played.san} on the board.</p>
            )}
            {mode.kind === "checking" && <p className="text-muted">Checking your move…</p>}
            {mode.kind === "result" && (
              <p className={`font-semibold ${verdictColor}`} data-verdict={mode.result.verdict}>
                {mode.result.san}: {mode.result.message}
              </p>
            )}
            {mode.kind === "reveal" && (
              <p className="font-semibold">
                Twin +200 would play {better.san} (the blue arrow). Your winning chances: {Math.round(better.win)}%.
              </p>
            )}
            {error && <p className="text-loss">{error}</p>}
          </div>

          <div className="flex flex-wrap gap-2">
            {mode.kind === "summary" && <Button onClick={() => setMode({ kind: "trying" })}>Try again</Button>}
            {(mode.kind === "result" || mode.kind === "reveal") && (
              <Button onClick={() => setMode({ kind: "trying" })}>Try another move</Button>
            )}
            {mode.kind === "result" && (
              <Button onClick={() => setMode({ kind: "reveal" })} quiet>
                Show Twin +200&apos;s move
              </Button>
            )}
            {(mode.kind === "result" || mode.kind === "reveal") && (
              <Button onClick={() => onPlayOn(moment.ply, moment.play_on_token)} quiet>
                Play on from here
              </Button>
            )}
          </div>
        </div>
      </div>
    </li>
  );
}

/** Your winning chances: what you kept (blue), what this move gave away (orange). */
function Chances({ before, after, better }: { before: number; after: number; better: number }) {
  const kept = Math.min(before, after);
  const lost = Math.max(0, before - after);
  const label = `Your winning chances went from ${Math.round(before)}% to ${Math.round(after)}%`;
  return (
    <div>
      <p className="flex flex-wrap items-baseline justify-between gap-x-3">
        <span>Your winning chances</span>
        <span className="font-display text-lg font-bold tabular-nums">
          {Math.round(before)}% → {Math.round(after)}%
        </span>
      </p>
      <div className="mt-1 flex h-3 overflow-hidden rounded-[4px] bg-square/60" role="img" aria-label={label} title={label}>
        <span className="h-full bg-win" style={{ width: `${kept}%` }} />
        <span className="h-full bg-loss" style={{ width: `${lost}%` }} />
      </div>
      <p className="mt-1 text-xs text-muted">
        Orange is what this move gave away. With Twin +200&apos;s move: {Math.round(better)}%.
      </p>
    </div>
  );
}

function Button({ onClick, children, quiet }: { onClick: () => void; children: React.ReactNode; quiet?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={
        quiet
          ? "rounded-lg border-2 border-ink/20 px-3 py-1.5 font-semibold hover:border-ink"
          : "rounded-lg bg-ink px-4 py-2 font-semibold text-paper hover:bg-ink/90"
      }
    >
      {children}
    </button>
  );
}
