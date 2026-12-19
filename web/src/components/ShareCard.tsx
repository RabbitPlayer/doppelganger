"use client";

import { useEffect, useState } from "react";

import { speedName } from "@/lib/labels";

import { CopyLinkButton } from "./CopyLinkButton";
import { useLang, useT } from "./Language";

export const BRILLIANT_READY = "brilliant-ready"; // sent when the brilliant-move count appears: redraw the card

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
  const lang = useLang();
  const t = useT();
  useEffect(() => {
    const redraw = () => setBrilliant(true);
    window.addEventListener(BRILLIANT_READY, redraw);
    return () => window.removeEventListener(BRILLIANT_READY, redraw);
  }, []);
  const key = speed?.toLowerCase();
  const isDefault = speed === defaultSpeed;

  // ?b=1 only makes it a new address, so the browser fetches the card again (now with the brilliant moves)
  const query = [key && `speed=${key}`, lang !== "en" && `lang=${lang}`, brilliant && "b=1"].filter(Boolean).join("&");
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
        <h2 className="heading-2xl">{t("Share your report", "Поделись отчётом")}</h2>
        <p className="mt-2 text-ink/80">
          {t(
            "Download this card to post on social media, or copy the link. When you paste the link in a chat, this card shows up as the preview.",
            "Скачай карточку для соцсетей или скопируй ссылку. Если вставить ссылку в чат, карточка появится как превью.",
          )}
        </p>

        {ratings.length > 1 && (
          <fieldset className="mt-5">
            <legend className="text-sm font-semibold text-muted">{t("Rating on the card", "Рейтинг на карточке")}</legend>
            <p className="text-sm text-ink/80">
              {t(
                "You have a different rating for each speed of game. Pick the one you want to show off.",
                "Для каждого контроля времени рейтинг свой. Выбери, какой показать.",
              )}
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
                      active ? "bg-action text-on-action" : "hover:bg-ink/10"
                    }`}
                  >
                    {speedName(r.speed, t)} {r.rating}
                    {r.speed === defaultSpeed && <span className="sr-only"> {t("(most played)", "(самый частый)")}</span>}
                  </button>
                );
              })}
            </div>
          </fieldset>
        )}

        <div className="mt-5 flex flex-wrap gap-3">
          <a href={downloadUrl} download className="rounded-lg bg-action px-5 py-3 font-semibold text-on-action hover:bg-action/90">
            {t("Download image", "Скачать картинку")}
          </a>
          <CopyLinkButton path={sharePath} />
        </div>
      </div>
    </section>
  );
}
