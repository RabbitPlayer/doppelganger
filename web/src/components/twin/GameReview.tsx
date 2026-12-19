"use client";

import { useEffect, useState } from "react";

import { plural, withLang } from "@/lib/i18n";
import type { Review } from "@/lib/review";

import { useLang, useT } from "../Language";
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
  const lang = useLang();
  const t = useT();
  const failed = t("We couldn't review this game.", "Не получилось разобрать эту партию.");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const response = await fetch(withLang(`/api/twin/${platform}/${encodeURIComponent(username)}/review`, lang), {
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
        if (!response.ok) throw new Error(data.detail ?? failed);
        if (!cancelled) setState({ kind: "done", review: data as Review });
      } catch (err) {
        if (!cancelled) {
          setState({ kind: "error", message: err instanceof Error ? err.message : failed });
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [platform, username, speed, you, game, fromPly, token, attempt, lang, failed]);

  function retry() {
    setState({ kind: "loading" });
    setAttempt((n) => n + 1);
  }

  if (state.kind === "loading") {
    return (
      <section id="game-review" className="mt-6" role="status">
        <h2 className="heading-2xl">{t("Reviewing your game…", "Разбираем твою партию…")}</h2>
        <p className="mt-1 text-sm text-ink/80">
          {t(
            "A chess engine checks every one of your moves, then your better twin looks at the ones that cost you most. This takes a few seconds.",
            "Шахматный движок проверяет каждый твой ход, а потом двойник посильнее смотрит на те, что стоили дороже всего. Это займёт несколько секунд.",
          )}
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
        <h2 className="heading-2xl">{t("Game review", "Разбор партии")}</h2>
        <p className="mt-1 text-sm">{state.message}</p>
        <button type="button" onClick={retry} className="mt-2 text-sm font-semibold underline">
          {t("Try again", "Попробовать ещё раз")}
        </button>
      </section>
    );
  }

  const { review } = state;
  if (review.status === "engine_failed") {
    return (
      <section id="game-review" className="mt-6">
        <h2 className="heading-2xl">{t("Game review", "Разбор партии")}</h2>
        <p className="mt-1 text-sm">
          {t("The chess engine stopped while checking your game.", "Шахматный движок остановился во время проверки партии.")}
        </p>
        <button type="button" onClick={retry} className="mt-2 text-sm font-semibold underline">
          {t("Try again", "Попробовать ещё раз")}
        </button>
      </section>
    );
  }
  if (review.status === "no_engine") {
    return (
      <section id="game-review" className="mt-6">
        <h2 className="heading-2xl">{t("Game review", "Разбор партии")}</h2>
        <p className="mt-1 text-sm">
          {t(
            "The review needs the chess engine (Stockfish) on the server, and it isn't installed there.",
            "Для разбора на сервере нужен шахматный движок (Stockfish), а он там не установлен.",
          )}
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
          <h2 className="heading-2xl">
            {brilliant > 0
              ? t(
                  `${brilliant} brilliant ${brilliant === 1 ? "move" : "moves"}!`,
                  `${brilliant} ${plural(brilliant, "блестящий ход", "блестящих хода", "блестящих ходов")}!`,
                )
              : t(
                  `${best.length} great ${best.length === 1 ? "move" : "moves"}`,
                  `${best.length} ${plural(best.length, "отличный ход", "отличных хода", "отличных ходов")}`,
                )}
          </h2>
          <p className="mt-1 text-sm text-ink/80">
            {t(
              "Brilliant !! means you offered material (it could be taken) and it was the best move, one that few players at your rating would find. Great ! means it was the only good move: every other move would have cost you a lot.",
              "Блестящий ход !! это жертва (фигуру или пешку можно взять), и при этом лучший ход, который мало кто с твоим рейтингом нашёл бы. Отличный ход ! это единственный хороший ход: любой другой стоил бы тебе дорого.",
            )}
          </p>
          <ol className="mt-4 space-y-4">
            {best.map((h, i) => (
              <HighlightCard key={h.ply} highlight={h} index={i + 1} you={you} />
            ))}
          </ol>
        </div>
      )}
      <h2 className="heading-2xl">
        {n === 0
          ? t("No big mistakes", "Без больших ошибок")
          : t(
              `${n} ${n === 1 ? "moment" : "moments"} where your better twin played differently`,
              `${n} ${plural(n, "момент", "момента", "моментов")}, где двойник посильнее сыграл бы иначе`,
            )}
      </h2>
      <p className="mt-1 text-sm text-ink/80">
        {n === 0
          ? t("Your better twin wouldn't have changed much in this game.", "Двойник посильнее почти ничего не изменил бы в этой партии.")
          : t(
              `The moves that cost you most, worst first, and what Twin +200 (rated ${review.better_elo}) would have played instead.`,
              `Ходы, которые стоили тебе дороже всего, начиная с самого важного, и что вместо них сыграл бы двойник +200 (рейтинг ${review.better_elo}).`,
            )}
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
              speed={speed}
              you={you}
              onPlayOn={onPlayOn}
            />
          ))}
        </ol>
      )}
    </section>
  );
}
