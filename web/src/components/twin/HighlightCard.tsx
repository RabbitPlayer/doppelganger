"use client";

import { useEffect, useRef, useState } from "react";

import type { Highlight } from "@/lib/review";
import { playSound, ratingSound } from "@/lib/sounds";

import { useT } from "../Language";
import { PlayBoard } from "./PlayBoard";

const SPARKS = Array.from({ length: 12 }, (_, i) => i); // a little burst around the "!!" badge

type Props = {
  highlight: Highlight;
  index: number;
  you: "w" | "b";
  idPrefix?: string; // board squares get ids from it (two lists of cards on one page need different ones)
  children?: React.ReactNode; // extra lines under the sentence (the report links to the game)
};

/** One of your best moves in the review: Brilliant !! (with a short celebration) or Great !. Both with a chime. */
export function HighlightCard({ highlight, index, you, idPrefix = "highlight", children }: Props) {
  const t = useT();
  const brilliant = highlight.label === "brilliant";
  // Celebrate when the card comes into view (the review often appears below the screen).
  const badge = useRef<HTMLSpanElement>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const element = badge.current;
    if (!element) return;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        setSeen(true);
        const chime = ratingSound(highlight.label);
        if (chime) playSound(chime);
        observer.disconnect();
      }
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [highlight.label]);
  const arrow = {
    startSquare: highlight.uci.slice(0, 2),
    endSquare: highlight.uci.slice(2, 4),
    color: "var(--arrow-better)",
  };
  return (
    <li className="rounded-xl border-2 border-win/30 bg-card p-4 shadow-sm" data-highlight={highlight.label}>
      <h3 className="flex items-center gap-3 heading-xl">
        <span ref={badge} className="relative inline-flex">
          <span className="rounded-full bg-win px-2.5 py-0.5 text-paper">{highlight.symbol}</span>
          {brilliant && seen && (
            <span className="celebrate pointer-events-none absolute inset-0" aria-hidden="true">
              {SPARKS.map((i) => (
                <span key={i} className="spark" style={{ "--a": `${i * 30}deg`, "--d": `${(i % 3) * 60}ms` } as React.CSSProperties} />
              ))}
            </span>
          )}
        </span>
        <span>
          {brilliant ? t("Brilliant", "Блестящий ход") : t("Great", "Отличный ход")}: {highlight.move_number}
          {you === "w" ? ". " : "… "}
          {highlight.san}
        </span>
      </h3>
      <div className="mt-3 grid gap-4 sm:grid-cols-[200px_minmax(0,1fr)]">
        <div className="w-full max-w-[320px]">
          <PlayBoard
            id={`${idPrefix}-${index}-board`}
            fen={highlight.fen}
            orientation={you === "w" ? "white" : "black"}
            you={you}
            canMove={false}
            onMove={() => {}}
            arrows={[arrow]}
          />
        </div>
        <div className="min-w-0 space-y-2 text-sm">
          <p className="text-base leading-snug font-medium">{highlight.explanation}</p>
          <p>
            {t("Your winning chances after it:", "Твои шансы на победу после него:")} <strong className="tabular-nums">{Math.round(highlight.win_after)}%</strong>
          </p>
          {children}
        </div>
      </div>
    </li>
  );
}
