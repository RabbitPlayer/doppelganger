"use client";

import { useEffect, useState } from "react";

import { gamesRu, type Lang, plural, withLang } from "@/lib/i18n";
import { speedName } from "@/lib/labels";
import type { Brilliant, BrilliantMove, Platform } from "@/lib/report";
import { PLATFORM_NAMES } from "@/lib/report";
import type { Highlight } from "@/lib/review";

import { useLang, useT } from "./Language";
import { BRILLIANT_READY } from "./ShareCard";
import { SoundButton } from "./SoundButton";
import { HighlightCard } from "./twin/HighlightCard";

const POLL_MS = 3000;
const MAX_POLLS = 60; // about 3 minutes; looking usually takes 5-10 seconds

async function fetchBrilliant(platform: Platform, username: string, lang: Lang): Promise<Brilliant> {
  try {
    const response = await fetch(withLang(`/api/report/${platform}/${encodeURIComponent(username)}/brilliant`, lang));
    return response.ok ? await response.json() : { status: "unavailable" };
  } catch {
    return { status: "unavailable" };
  }
}

function asHighlight(move: BrilliantMove): Highlight {
  return { ...move, label: "brilliant", symbol: "!!" };
}

function playedOn(seconds: number, lang: Lang): string {
  const date = new Date(seconds * 1000);
  if (lang === "ru") {
    return date.toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" }).replace(" г.", "");
  }
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

/** The Style Report's "brilliant moves" section: looked for in the background, then shown with a celebration. */
export function BrilliantMoves({ platform, username }: { platform: Platform; username: string }) {
  const [result, setResult] = useState<Brilliant | null>(null);
  const lang = useLang();
  const t = useT();

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function ask(polls: number) {
      const answer = await fetchBrilliant(platform, username, lang);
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
  }, [platform, username, lang]);

  if (result === null || result.status === "measuring") {
    return (
      <section className="mt-14" aria-live="polite">
        <h2 className="heading-2xl">{t("Brilliant moves", "Блестящие ходы")}</h2>
        <p className="mt-1 text-ink/80">
          {t("Looking for brilliant moves in your last 20 games…", "Ищем блестящие ходы в твоих последних 20 партиях…")}
        </p>
      </section>
    );
  }
  if (result.status !== "done") return null; // no engine on the server, or it failed: leave the section out

  const site = PLATFORM_NAMES[platform];
  return (
    <section id="brilliant-moves" className="mt-14">
      <div className="flex items-start justify-between gap-3">
        <h2 className="heading-2xl">
          {result.count > 0
            ? t(
                `${result.count} brilliant ${result.count === 1 ? "move" : "moves"} in your last ${result.games} games!`,
                `${result.count} ${plural(result.count, "блестящий ход", "блестящих хода", "блестящих ходов")}! Проверено: ${gamesRu(result.games)}`,
              )
            : t(
                `No brilliant moves in your last ${result.games} games yet`,
                `Блестящих ходов пока нет. Проверено: ${gamesRu(result.games)}`,
              )}
        </h2>
        {result.count > 0 && <SoundButton />}
      </div>
      <p className="mt-1 max-w-2xl text-ink/80">
        {t(
          "A brilliant move (!!) offers material, like a piece the other side can take, and is still the best move: one that few players at your rating would find. They're rare: in our tests, a player rated about 1800 made one every 20 to 30 games.",
          "Блестящий ход (!!) что-то жертвует, например фигуру, которую соперник может взять, и всё равно это лучший ход, причём мало кто с твоим рейтингом его нашёл бы. Такие ходы редки: в наших проверках у игрока с рейтингом около 1800 один такой ход встречался раз в 20–30 партий.",
        )}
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
                {speedName(move.speed, t)}
                {t(" game", "")}, {playedOn(move.played_at, lang)}.{" "}
                <a href={move.url} target="_blank" rel="noreferrer" className="font-semibold text-ink underline">
                  {t("See the game on", "Открыть партию на")} {site}
                </a>
              </p>
            </HighlightCard>
          ))}
        </ol>
      )}
    </section>
  );
}
