"use client";

import { useEffect, useState } from "react";

import type { Quality } from "@/lib/twin";

const POLL_MS = 4000;
const TWIN_BAR = "#2563c9"; // the twin: brand blue
const BASELINE_BAR = "#8593a3"; // comparisons: grey, still 3:1 against the white card

/** Move-match %: how often the twin picks the move you actually played, next to plain Maia-2 and
 *  random moves. While it's being measured (about a minute), it checks again every few seconds. */
export function MoveMatch({ platform, username, initial }: { platform: string; username: string; initial: Quality }) {
  const [quality, setQuality] = useState<Quality>(initial);
  const waiting = quality.status === "measuring" || quality.status === "not_started";

  useEffect(() => {
    if (!waiting) return;
    let stopped = false;
    const timer = setInterval(async () => {
      try {
        const response = await fetch(`/api/twin/${platform}/${encodeURIComponent(username)}/quality`);
        if (response.ok && !stopped) setQuality(await response.json());
      } catch {
        // try again on the next tick
      }
    }, POLL_MS);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [waiting, platform, username]);

  return (
    <section className="rounded-xl bg-white p-5 shadow-[0_1px_0_rgba(27,42,65,0.06)]" aria-live="polite">
      <h2 className="font-display text-xl font-bold">How often your twin plays your move</h2>
      {quality.status === "done" ? (
        <Result q={quality} />
      ) : quality.status === "too_few_games" ? (
        <p className="mt-2 text-sm text-ink/80">Play a few more games and we can measure this.</p>
      ) : quality.status === "failed" ? (
        <p className="mt-2 text-sm text-ink/80">{quality.message}</p>
      ) : (
        <div className="mt-2" role="status">
          <p className="text-sm text-ink/80">
            Measuring: we hide your newest games and check how often your twin would have played your moves. This
            takes about a minute; you can start playing meanwhile.
          </p>
          <div className="mt-3 h-1.5 w-40 overflow-hidden rounded-full bg-square">
            <div className="h-full w-1/3 animate-pulse rounded-full bg-ink" />
          </div>
        </div>
      )}
    </section>
  );
}

function Result({ q }: { q: Extract<Quality, { status: "done" }> }) {
  const rows = [
    { label: "Your twin", value: q.twin_pct, color: TWIN_BAR, note: "your openings, then Maia-2 at your rating" },
    { label: "Plain Maia-2", value: q.maia_pct, color: BASELINE_BAR, note: "the same AI without your openings" },
    { label: "Random moves", value: q.random_pct, color: BASELINE_BAR, note: "any legal move" },
  ];
  return (
    <>
      <p className="mt-2 flex items-baseline gap-3">
        <span className="font-display text-5xl font-extrabold">{Math.round(q.twin_pct)}%</span>
        <span className="text-sm text-ink/80">of your moves matched exactly</span>
      </p>
      <p className="mt-1 text-sm text-ink/80">
        We hid your newest {q.test_games} games, built your twin from your older games, then checked {q.positions}{" "}
        of your moves: how often would it have played exactly what you played?
      </p>

      <ul className="mt-4 space-y-3" aria-label="Move match compared">
        {rows.map((row) => (
          <li key={row.label}>
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="font-semibold">{row.label}</span>
              <span className="font-semibold tabular-nums">{row.value}%</span>
            </div>
            <div
              className="mt-1 h-3"
              title={`${row.label}: ${row.value}% of your moves matched (${row.note})`}
              role="img"
              aria-label={`${row.label}: ${row.value}%`}
            >
              <div
                className="h-full rounded-r-[4px]"
                style={{ width: `${Math.max(row.value, 0.5)}%`, background: row.color }}
              />
            </div>
            <p className="mt-0.5 text-xs text-muted">{row.note}</p>
          </li>
        ))}
      </ul>

      {q.book_twin_pct !== null && q.book_maia_pct !== null && (
        <p className="mt-4 text-sm text-ink/80">
          The difference comes from your openings: while a position is in your games, your twin plays your move{" "}
          {Math.round(q.book_twin_pct)}% of the time, plain Maia-2 only {Math.round(q.book_maia_pct)}%.
        </p>
      )}
      <p className="mt-2 text-xs text-muted">
        Even you don&apos;t play the same move every time, so no bot gets near 100%. Your twin also picks with a bit of
        randomness to feel human, so in real games it matches about {Math.round(q.twin_sampled_pct)}%.
        {q.small_sample && ` Based on only ${q.positions} moves, so this can move a few points either way.`}
      </p>
    </>
  );
}
