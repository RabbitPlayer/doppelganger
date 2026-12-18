import { gamesRu, plural, type Words } from "@/lib/i18n";
import { labelName } from "@/lib/labels";
import type { Bucket } from "@/lib/report";
import { getT } from "@/lib/serverLang";

/** Legend for the win / draw / loss bars. Shown once per page. */
export async function ScoreLegend() {
  const t = await getT();
  const items = [
    ["bg-win", t("Win", "Победа")],
    ["bg-draw", t("Draw", "Ничья")],
    ["bg-loss", t("Loss", "Поражение")],
  ];
  return (
    <ul className="flex gap-5 text-sm text-muted" aria-label={t("Bar colours", "Цвета полосок")}>
      {items.map(([color, label]) => (
        <li key={label} className="flex items-center gap-2">
          <span className={`inline-block h-3 w-3 rounded-sm ${color}`} aria-hidden="true" />
          {label}
        </li>
      ))}
    </ul>
  );
}

/** One row: label, win/draw/loss bar, score %, and the counts written out. */
export async function ScoreRow({ bucket, hint }: { bucket: Bucket; hint?: Words }) {
  const t = await getT();
  const label = labelName(bucket.label, t);
  const { games, wins, draws, losses, score_pct, few } = bucket;
  const segments = [
    { n: wins, color: "bg-win", name: t("wins", plural(wins, "победа", "победы", "побед")) },
    { n: draws, color: "bg-draw", name: t("draws", plural(draws, "ничья", "ничьи", "ничьих")) },
    { n: losses, color: "bg-loss", name: t("losses", plural(losses, "поражение", "поражения", "поражений")) },
  ].filter((s) => s.n > 0);
  const summary = t(
    `${label}: ${score_pct}% score in ${games} games (${wins} wins, ${draws} draws, ${losses} losses)`,
    `${label}: результат ${score_pct}%, ${gamesRu(games)} (побед: ${wins}, ничьих: ${draws}, поражений: ${losses})`,
  );

  return (
    <li className={`grid grid-cols-[minmax(0,9rem)_1fr_3.5rem] items-center gap-x-3 gap-y-1 py-1.5 ${few ? "opacity-60" : ""}`}>
      <span className="text-sm leading-tight font-medium" title={label}>
        {label}
      </span>
      <div className="flex h-3 gap-[2px]" role="img" aria-label={summary} title={summary}>
        {segments.map((s, i) => (
          <span
            key={s.name}
            title={`${s.n} ${s.name}`}
            className={`${s.color} h-full ${i === 0 ? "rounded-l-[4px]" : ""} ${i === segments.length - 1 ? "rounded-r-[4px]" : ""}`}
            style={{ flexGrow: s.n, flexBasis: 0 }}
          />
        ))}
      </div>
      <span className="text-right heading-lg tabular-nums">{score_pct ?? "–"}%</span>
      <span className="col-start-2 col-end-4 -mt-1 text-xs text-muted">
        {t(
          `${games} ${games === 1 ? "game" : "games"}: ${wins} won, ${draws} drawn, ${losses} lost`,
          `${gamesRu(games)}: побед ${wins}, ничьих ${draws}, поражений ${losses}`,
        )}
        {few ? t(". Too few games to be sure.", ". Партий мало, вывод неточный.") : ""}
      </span>
      {hint && <span className="col-span-3 text-sm text-ink/80">{t(...hint)}</span>}
    </li>
  );
}

/** A list of score rows. `hints` adds a plain line under specific rows, by label. */
export async function ScoreList({
  buckets,
  empty,
  hints = {},
}: {
  buckets: Bucket[];
  empty?: string;
  hints?: Record<string, Words>;
}) {
  const t = await getT();
  const rows = buckets.filter((b) => b.games > 0);
  if (rows.length === 0) return <p className="text-sm text-muted">{empty ?? t("No games yet.", "Партий пока нет.")}</p>;
  return (
    <ul className="space-y-1">
      {rows.map((b) => (
        <ScoreRow key={b.label} bucket={b} hint={hints[b.label]} />
      ))}
    </ul>
  );
}
