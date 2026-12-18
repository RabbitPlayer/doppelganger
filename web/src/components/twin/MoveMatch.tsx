"use client";

import { useEffect, useState } from "react";

import { decimal, plural, withLang } from "@/lib/i18n";
import type { Quality } from "@/lib/twin";

import { useLang, useT } from "../Language";

const POLL_MS = 4000;
const TWIN_BAR = "#2563c9"; // the twin: brand blue
const BASELINE_BAR = "#8593a3"; // comparisons: grey, still 3:1 against the white card

/** Move-match %: how often the twin picks the move you actually played, next to plain Maia-2 and
 *  random moves. While it's being measured (about a minute), it checks again every few seconds. */
export function MoveMatch({ platform, username, initial }: { platform: string; username: string; initial: Quality }) {
  const [quality, setQuality] = useState<Quality>(initial);
  const lang = useLang();
  const t = useT();
  const waiting = quality.status === "measuring" || quality.status === "not_started";

  useEffect(() => {
    if (!waiting) return;
    let stopped = false;
    const timer = setInterval(async () => {
      try {
        const response = await fetch(withLang(`/api/twin/${platform}/${encodeURIComponent(username)}/quality`, lang));
        if (response.ok && !stopped) setQuality(await response.json());
      } catch {
        // try again on the next tick
      }
    }, POLL_MS);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [waiting, platform, username, lang]);

  return (
    <section className="rounded-xl bg-white p-5 shadow-[0_1px_0_rgba(27,42,65,0.06)]" aria-live="polite">
      <h2 className="heading-xl">{t("How often your twin plays your move", "Как часто двойник ходит как ты")}</h2>
      {quality.status === "done" ? (
        <Result q={quality} />
      ) : quality.status === "too_few_games" ? (
        <p className="mt-2 text-sm text-ink/80">
          {t("Play a few more games and we can measure this.", "Сыграй ещё несколько партий, и мы сможем это измерить.")}
        </p>
      ) : quality.status === "failed" ? (
        <p className="mt-2 text-sm text-ink/80">{quality.message}</p>
      ) : (
        <div className="mt-2" role="status">
          <p className="text-sm text-ink/80">
            {t(
              "Measuring: we hide your newest games and check how often your twin would have played your moves. This takes about a minute; you can start playing meanwhile.",
              "Измеряем: прячем твои самые новые партии и смотрим, как часто двойник сделал бы твои ходы. Это займёт около минуты, а пока можно начать партию.",
            )}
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
  const t = useT();
  const rows = [
    { label: t("Your twin", "Твой двойник"), value: q.twin_pct, color: TWIN_BAR, note: t("your openings, then Maia-2 at your rating", "твои дебюты, дальше Maia-2 с твоим рейтингом") },
    { label: t("Plain Maia-2", "Просто Maia-2"), value: q.maia_pct, color: BASELINE_BAR, note: t("the same AI without your openings", "тот же ИИ, но без твоих дебютов") },
    { label: t("Random moves", "Случайные ходы"), value: q.random_pct, color: BASELINE_BAR, note: t("any legal move", "любой возможный ход") },
  ];
  return (
    <>
      <p className="mt-2 flex items-baseline gap-3">
        <span className="font-display text-[2.5rem] leading-tight font-extrabold">{Math.round(q.twin_pct)}%</span>
        <span className="text-sm text-ink/80">{t("of your moves matched exactly", "твоих ходов совпали точь-в-точь")}</span>
      </p>
      <p className="mt-1 text-sm text-ink/80">
        {t(
          `We hid your newest ${q.test_games} games, built your twin from your older games, then checked ${q.positions} of your moves: how often would it have played exactly what you played?`,
          `Мы спрятали твои самые новые партии (${q.test_games}), собрали двойника из более старых и проверили ${q.positions} ${plural(q.positions, "твой ход", "твоих хода", "твоих ходов")}: как часто он сходил бы точно так же?`,
        )}
      </p>

      <ul className="mt-4 space-y-3" aria-label={t("Move match compared", "Сравнение совпадений")}>
        {rows.map((row) => (
          <li key={row.label}>
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="font-semibold">{row.label}</span>
              <span className="font-semibold tabular-nums">{decimal(row.value, t)}%</span>
            </div>
            <div
              className="mt-1 h-3"
              title={t(
                `${row.label}: ${row.value}% of your moves matched (${row.note})`,
                `${row.label}: совпало ${decimal(row.value, t)}% твоих ходов (${row.note})`,
              )}
              role="img"
              aria-label={`${row.label}: ${decimal(row.value, t)}%`}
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
          {t(
            `The difference comes from your openings: while a position is in your games, your twin plays your move ${Math.round(q.book_twin_pct)}% of the time, plain Maia-2 only ${Math.round(q.book_maia_pct)}%.`,
            `Разница из-за твоих дебютов: пока позиция встречается в твоих партиях, двойник делает твой ход в ${Math.round(q.book_twin_pct)}% случаев, а просто Maia-2 только в ${Math.round(q.book_maia_pct)}%.`,
          )}
        </p>
      )}
      <p className="mt-2 text-xs text-muted">
        {t(
          `Even you don't play the same move every time, so no bot gets near 100%. Your twin also picks with a bit of randomness to feel human, so in real games it matches about ${Math.round(q.twin_sampled_pct)}%.`,
          `Даже ты не всегда ходишь одинаково, поэтому близко к 100% не подойдёт ни один бот. Ещё двойник выбирает ходы с долей случайности, чтобы играть как человек, поэтому в настоящей партии совпадает около ${Math.round(q.twin_sampled_pct)}%.`,
        )}
        {q.small_sample &&
          t(
            ` Based on only ${q.positions} moves, so this can move a few points either way.`,
            ` Ходов для проверки мало (${q.positions}), поэтому цифра может сдвинуться на несколько процентов.`,
          )}
      </p>
    </>
  );
}
