"use client";

import { type RatingLabel, RATINGS } from "@/lib/ratings";

import { useT } from "../Language";

/** A move's rating next to the move: "!!", "?"… The full name is there for screen readers and on hover. */
export function RatingMark({ label }: { label: RatingLabel }) {
  const t = useT();
  const { mark, name: words, color } = RATINGS[label];
  const name = t(...words);
  return (
    <span role="img" aria-label={name} title={name} data-rating={label} className="font-extrabold" style={{ color }}>
      {mark}
    </span>
  );
}

/** A move's rating on the board, in the top right corner of the square it was played to.
 *  Sized in cqw (1% of the board's width), so it fits any board. */
export function BoardRating({ square, label, flipped }: { square: string; label: RatingLabel; flipped: boolean }) {
  const t = useT();
  const { mark, name: words, color } = RATINGS[label];
  const name = t(...words);
  const file = square.charCodeAt(0) - 97;
  const rank = Number(square[1]) - 1;
  const column = flipped ? 7 - file : file;
  const row = flipped ? rank : 7 - rank;
  return (
    <span
      role="img"
      aria-label={name}
      title={name}
      data-board-rating={label}
      className="pointer-events-none absolute z-10 flex size-[5.4cqw] items-center justify-center rounded-full border-[0.4cqw] border-paper text-[3cqw] leading-none font-extrabold text-paper shadow-md"
      style={{
        background: color,
        // the badge's centre sits on the square's corner, but stays inside the board
        left: `min(${(column + 1) * 12.5 - 3.6}cqw, 94.2cqw)`,
        top: `max(${row * 12.5 - 1.8}cqw, 0.4cqw)`,
      }}
    >
      {mark}
    </span>
  );
}
