"use client";

import { useEffect, useState } from "react";

export const BRILLIANT_READY = "brilliant-ready"; // sent when the brilliant-move count appears: redraw the card

import { CopyLinkButton } from "./CopyLinkButton";

type Rating = { speed: string; rating: number };

/**
 * The shareable card with a switch to pick which rating it shows (bullet, blitz, rapid…).
 * The picture, the download and the copied link all follow the switch.
 */
export function ShareCard({
  reportPath,
  ratings,
  defaultSpeed,
  initialSpeed,
  alt,
}: {
  reportPath: string;
  ratings: Rating[];
  defaultSpeed: string | null;
  initialSpeed: string | null;
  alt: string;
}) {
  const [speed, setSpeed] = useState(initialSpeed ?? defaultSpeed);
  const [brilliant, setBrilliant] = useState(false);
  useEffect(() => {
    const redraw = () => setBrilliant(true);
    window.addEventListener(BRILLIANT_READY, redraw);
    return () => window.removeEventListener(BRILLIANT_READY, redraw);
  }, []);
  const key = speed?.toLowerCase();
  const isDefault = speed === defaultSpeed;

  // ?b=1 only makes it a new address, so the browser fetches the card again (now with the brilliant moves)
  const query = [key && `speed=${key}`, brilliant && "b=1"].filter(Boolean).join("&");
  const cardUrl = `${reportPath}/card${query ? `?${query}` : ""}`;
  const downloadUrl = `${cardUrl}${query ? "&" : "?"}download=1`;
  // Only add ?card= to the shared link when it differs from the default, to keep links short.
  const sharePath = isDefault || !key ? reportPath : `${reportPath}?card=${key}`;

  return (
    <section className="mt-14 grid items-center gap-8 md:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      {/* eslint-disable-next-line @next/next/no-img-element -- the card is already a generated PNG */}
      <img
        src={cardUrl}
        alt={alt}
        width={1200}
        height={630}
        className="h-auto w-full rounded-xl bg-square shadow-[0_1px_0_rgba(27,42,65,0.08),0_12px_32px_-12px_rgba(27,42,65,0.35)]"
      />
      <div>
        <h2 className="font-display text-2xl font-bold">Share your report</h2>
        <p className="mt-2 text-ink/80">
          Download this card to post on social media, or copy the link. When you paste the link in a chat, this card
          shows up as the preview.
        </p>

        {ratings.length > 1 && (
          <fieldset className="mt-5">
            <legend className="text-sm font-semibold text-muted">Rating on the card</legend>
            <p className="text-sm text-ink/80">
              You have a different rating for each speed of game. Pick the one you want to show off.
            </p>
            <div className="mt-2 inline-flex flex-wrap rounded-lg border-2 border-ink p-0.5">
              {ratings.map((r) => {
                const active = r.speed === speed;
                return (
                  <button
                    key={r.speed}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setSpeed(r.speed)}
                    className={`rounded-md px-3 py-1.5 text-sm font-semibold ${
                      active ? "bg-ink text-paper" : "hover:bg-ink/10"
                    }`}
                  >
                    {r.speed} {r.rating}
                    {r.speed === defaultSpeed && <span className="sr-only"> (most played)</span>}
                  </button>
                );
              })}
            </div>
          </fieldset>
        )}

        <div className="mt-5 flex flex-wrap gap-3">
          <a href={downloadUrl} download className="rounded-lg bg-ink px-5 py-3 font-semibold text-paper hover:bg-ink/90">
            Download image
          </a>
          <CopyLinkButton path={sharePath} />
        </div>
      </div>
    </section>
  );
}
