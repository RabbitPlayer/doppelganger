"use client";

import { useEffect, useRef } from "react";

import type { RatingLabel } from "@/lib/ratings";

import { useT } from "../Language";
import { RatingMark } from "./RatingMark";
import { SourceBadge } from "./SourceBadge";

export type PlayedMove = {
  san: string;
  uci: string;
  by: "you" | "twin";
  source?: "book" | "maia";
  detail?: string;
};

/** The game so far, two moves per row (White, Black). Twin moves carry their badge, and with move ratings on,
 *  every rated move its mark (`ratings`: one entry per move). */
export function MoveList({ moves, ratings = [] }: { moves: PlayedMove[]; ratings?: (RatingLabel | null)[] }) {
  const box = useRef<HTMLDivElement>(null);
  const t = useT();
  useEffect(() => {
    // Show the newest move by scrolling only this box. (scrollIntoView would also scroll the page,
    // which moved the board after every move.)
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [moves.length]);

  if (moves.length === 0) {
    return <p className="text-sm text-muted">{t("No moves yet.", "Ходов пока нет.")}</p>;
  }
  const rows: PlayedMove[][] = [];
  for (let i = 0; i < moves.length; i += 2) rows.push(moves.slice(i, i + 2));

  return (
    <div ref={box} className="max-h-64 overflow-y-auto rounded-lg bg-white/60 lg:max-h-[22rem]">
      <ol className="divide-y divide-ink/5 text-sm">
        {rows.map((pair, i) => (
          <li key={i} className="grid grid-cols-[2.25rem_1fr_1fr] items-center gap-x-2 px-3 py-1.5">
            <span className="tabular-nums text-muted">{i + 1}.</span>
            {pair.map((move, j) => {
              const rating = ratings[2 * i + j];
              return (
                <span key={j} className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5">
                  <span className="font-semibold">{move.san}</span>
                  {rating && <RatingMark label={rating} />}
                  {move.by === "twin" && move.source && <SourceBadge source={move.source} detail={move.detail} />}
                </span>
              );
            })}
          </li>
        ))}
      </ol>
    </div>
  );
}
