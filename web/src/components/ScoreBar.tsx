import type { Bucket } from "@/lib/report";

/** Legend for the win / draw / loss bars. Shown once per page. */
export function ScoreLegend() {
  const items = [
    ["bg-win", "Win"],
    ["bg-draw", "Draw"],
    ["bg-loss", "Loss"],
  ];
  return (
    <ul className="flex gap-5 text-sm text-muted" aria-label="Bar colours">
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
export function ScoreRow({ bucket, hint }: { bucket: Bucket; hint?: string }) {
  const { label, games, wins, draws, losses, score_pct, few } = bucket;
  const segments = [
    { n: wins, color: "bg-win", name: "wins" },
    { n: draws, color: "bg-draw", name: "draws" },
    { n: losses, color: "bg-loss", name: "losses" },
  ].filter((s) => s.n > 0);
  const summary = `${label}: ${score_pct}% score in ${games} games (${wins} wins, ${draws} draws, ${losses} losses)`;

  return (
    <li className={`grid grid-cols-[minmax(0,9rem)_1fr_3.5rem] items-center gap-x-3 gap-y-1 py-1.5 ${few ? "opacity-60" : ""}`}>
      <span className="truncate text-sm font-medium" title={label}>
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
      <span className="text-right font-display text-lg font-bold">{score_pct ?? "–"}%</span>
      <span className="col-start-2 col-end-4 -mt-1 text-xs text-muted">
        {games} {games === 1 ? "game" : "games"}: {wins} won, {draws} drawn, {losses} lost
        {few ? ". Too few games to be sure." : ""}
      </span>
      {hint && <span className="col-span-3 text-sm text-ink/80">{hint}</span>}
    </li>
  );
}

/** A list of score rows. `hints` adds a plain-English line under specific rows, by label. */
export function ScoreList({
  buckets,
  empty = "No games yet.",
  hints = {},
}: {
  buckets: Bucket[];
  empty?: string;
  hints?: Record<string, string>;
}) {
  const rows = buckets.filter((b) => b.games > 0);
  if (rows.length === 0) return <p className="text-sm text-muted">{empty}</p>;
  return (
    <ul className="space-y-1">
      {rows.map((b) => (
        <ScoreRow key={b.label} bucket={b} hint={hints[b.label]} />
      ))}
    </ul>
  );
}
