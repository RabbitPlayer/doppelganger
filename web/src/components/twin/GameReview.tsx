"use client";

import { useEffect, useState } from "react";

import type { Review } from "@/lib/review";

import { HighlightCard } from "./HighlightCard";
import { MomentCard } from "./MomentCard";

type State = { kind: "loading" } | { kind: "done"; review: Review } | { kind: "error"; message: string };

type Props = {
  platform: string;
  username: string;
  speed: string;
  you: "w" | "b";
  game: string; // the finished game: UCI moves separated by spaces
  fromPly: number; // after "play on": only review your moves from here
  token: string | null; // the server's stamp from the twin's last move (the review only accepts games played here)
  onPlayOn: (ply: number, playOnToken: string) => void;
};

/** After the game: "3 moments where your better twin played differently". */
export function GameReview({ platform, username, speed, you, game, fromPly, token, onPlayOn }: Props) {
  const [state, setState] = useState<State>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const response = await fetch(`/api/twin/${platform}/${encodeURIComponent(username)}/review`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            speed,
            you: you === "w" ? "white" : "black",
            moves: game ? game.split(" ") : [],
            from_ply: fromPly,
            token,
          }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail ?? "We couldn't review this game.");
        if (!cancelled) setState({ kind: "done", review: data as Review });
      } catch (err) {
        if (!cancelled) {
          setState({ kind: "error", message: err instanceof Error ? err.message : "We couldn't review this game." });
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [platform, username, speed, you, game, fromPly, token, attempt]);

  function retry() {
    setState({ kind: "loading" });
    setAttempt((n) => n + 1);
  }

  if (state.kind === "loading") {
    return (
      <section id="game-review" className="mt-6" role="status">
        <h2 className="font-display text-2xl font-bold">Reviewing your game…</h2>
        <p className="mt-1 text-sm text-ink/80">
          A chess engine checks every one of your moves, then your better twin looks at the ones that cost you most.
          This takes a few seconds.
        </p>
        <div className="mt-3 h-1.5 w-40 overflow-hidden rounded-full bg-square">
          <div className="h-full w-1/3 animate-pulse rounded-full bg-ink" />
        </div>
      </section>
    );
  }

  if (state.kind === "error") {
    return (
      <section id="game-review" className="mt-6">
        <h2 className="font-display text-2xl font-bold">Game review</h2>
        <p className="mt-1 text-sm">{state.message}</p>
        <button type="button" onClick={retry} className="mt-2 text-sm font-semibold underline">
          Try again
        </button>
      </section>
    );
  }

  const { review } = state;
  if (review.status === "engine_failed") {
    return (
      <section id="game-review" className="mt-6">
        <h2 className="font-display text-2xl font-bold">Game review</h2>
        <p className="mt-1 text-sm">The chess engine stopped while checking your game.</p>
        <button type="button" onClick={retry} className="mt-2 text-sm font-semibold underline">
          Try again
        </button>
      </section>
    );
  }
  if (review.status === "no_engine") {
    return (
      <section id="game-review" className="mt-6">
        <h2 className="font-display text-2xl font-bold">Game review</h2>
        <p className="mt-1 text-sm">
          The review needs the chess engine (Stockfish) on the server, and it isn&apos;t installed there.
        </p>
      </section>
    );
  }

  const n = review.moments.length;
  const best = review.highlights ?? [];
  const brilliant = best.filter((h) => h.label === "brilliant").length;
  return (
    <section id="game-review" className="mt-6">
      {best.length > 0 && (
        <div id="best-moves" className="mb-8">
          <h2 className="font-display text-2xl font-bold">
            {brilliant > 0
              ? `${brilliant} brilliant ${brilliant === 1 ? "move" : "moves"}!`
              : `${best.length} great ${best.length === 1 ? "move" : "moves"}`}
          </h2>
          <p className="mt-1 text-sm text-ink/80">
            Brilliant !! means you offered material (it could be taken) and it was the best move, one that few players at your rating
            would find. Great ! means it was the only good move: every other move would have cost you a lot.
          </p>
          <ol className="mt-4 space-y-4">
            {best.map((h, i) => (
              <HighlightCard key={h.ply} highlight={h} index={i + 1} you={you} />
            ))}
          </ol>
        </div>
      )}
      <h2 className="font-display text-2xl font-bold">
        {n === 0
          ? "No big mistakes"
          : `${n} ${n === 1 ? "moment" : "moments"} where your better twin played differently`}
      </h2>
      <p className="mt-1 text-sm text-ink/80">
        {n === 0
          ? "Your better twin wouldn't have changed much in this game."
          : `The moves that cost you most, biggest first, and what Twin +200 (rated ${review.better_elo}) would have played instead.`}
      </p>
      {n > 0 && (
        <ol className="mt-4 space-y-4">
          {review.moments.map((moment, i) => (
            <MomentCard
              key={moment.ply}
              moment={moment}
              index={i + 1}
              platform={platform}
              username={username}
              you={you}
              onPlayOn={onPlayOn}
            />
          ))}
        </ol>
      )}
    </section>
  );
}
