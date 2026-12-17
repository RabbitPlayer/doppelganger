"use client";

import { useEffect, useState } from "react";

import type { Brilliant, BrilliantMove, Platform } from "@/lib/report";
import { PLATFORM_NAMES } from "@/lib/report";
import type { Highlight } from "@/lib/review";

import { BRILLIANT_READY } from "./ShareCard";
import { HighlightCard } from "./twin/HighlightCard";

const POLL_MS = 3000;
const MAX_POLLS = 60; // about 3 minutes; looking usually takes 5-10 seconds

async function fetchBrilliant(platform: Platform, username: string): Promise<Brilliant> {
  try {
    const response = await fetch(`/api/report/${platform}/${encodeURIComponent(username)}/brilliant`);
    return response.ok ? await response.json() : { status: "unavailable" };
  } catch {
    return { status: "unavailable" };
  }
}

function asHighlight(move: BrilliantMove): Highlight {
  return { ...move, label: "brilliant", symbol: "!!" };
}

function playedOn(seconds: number): string {
  return new Date(seconds * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

/** The Style Report's "brilliant moves" section: looked for in the background, then shown with a celebration. */
export function BrilliantMoves({ platform, username }: { platform: Platform; username: string }) {
  const [result, setResult] = useState<Brilliant | null>(null);

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function ask(polls: number) {
      const answer = await fetchBrilliant(platform, username);
      if (stopped) return;
      setResult(answer);
      if (answer.status === "measuring" && polls < MAX_POLLS) {
        timer = setTimeout(() => void ask(polls + 1), POLL_MS);
      } else if (answer.status === "done" && answer.count > 0) {
        window.dispatchEvent(new Event(BRILLIANT_READY));
      }
    }
    void ask(0);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [platform, username]);

  if (result === null || result.status === "measuring") {
    return (
      <section className="mt-14" aria-live="polite">
        <h2 className="font-display text-2xl font-bold">Brilliant moves</h2>
        <p className="mt-1 text-ink/80">Looking for brilliant moves in your last 20 games…</p>
      </section>
    );
  }
  if (result.status !== "done") return null; // no engine on the server, or it failed: leave the section out

  const site = PLATFORM_NAMES[platform];
  return (
    <section id="brilliant-moves" className="mt-14">
      <h2 className="font-display text-2xl font-bold">
        {result.count > 0
          ? `${result.count} brilliant ${result.count === 1 ? "move" : "moves"} in your last ${result.games} games!`
          : `No brilliant moves in your last ${result.games} games yet`}
      </h2>
      <p className="mt-1 max-w-2xl text-ink/80">
        A brilliant move (!!) offers material, like a piece the other side can take, and is still the best move: one
        that few players at your rating would find. They&apos;re rare: in our tests, a player rated about 1800 made one
        every 20 to 30 games.
      </p>
      {result.count > 0 && (
        <ol className="mt-5 grid gap-4 lg:grid-cols-2">
          {result.moves.map((move, i) => (
            <HighlightCard
              key={`${move.game_id}-${move.ply}`}
              highlight={asHighlight(move)}
              index={i + 1}
              you={move.color === "white" ? "w" : "b"}
              idPrefix="brilliant"
            >
              <p className="text-muted">
                {move.speed.charAt(0).toUpperCase() + move.speed.slice(1)} game, {playedOn(move.played_at)}.{" "}
                <a href={move.url} target="_blank" rel="noreferrer" className="font-semibold text-ink underline">
                  See the game on {site}
                </a>
              </p>
            </HighlightCard>
          ))}
        </ol>
      )}
    </section>
  );
}
