import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Mirror } from "@/components/Mirror";
import { ScoreLegend, ScoreList } from "@/components/ScoreBar";
import { type Count, endingName, fetchReport, type Platform, PLATFORM_NAMES, type Report } from "@/lib/report";

type Props = PageProps<"/report/[platform]/[username]">;

function isPlatform(value: string): value is Platform {
  return value === "lichess" || value === "chesscom";
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { platform, username } = await params;
  const name = decodeURIComponent(username);
  const site = isPlatform(platform) ? PLATFORM_NAMES[platform] : "";
  return {
    title: `${name}'s Style Report | Doppelganger`,
    description: `How ${name} plays on ${site}: openings, results, habits and what to train first.`,
  };
}

export default function ReportPage({ params }: Props) {
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-10 sm:py-14">
      <Link href="/" className="font-display text-lg font-bold">
        Doppelganger
      </Link>
      <Suspense fallback={<Loading />}>
        <ReportLoader params={params} />
      </Suspense>
    </main>
  );
}

function Loading() {
  return (
    <div className="mt-16 max-w-xl" role="status">
      <p className="font-display text-3xl font-bold">Reading your games…</p>
      <p className="mt-3 text-muted">
        We&apos;re downloading your recent games and counting your habits. Big accounts can take up to a minute.
      </p>
      <div className="mt-6 h-1.5 w-48 overflow-hidden rounded-full bg-square">
        <div className="h-full w-1/3 animate-pulse rounded-full bg-ink" />
      </div>
    </div>
  );
}

async function ReportLoader({ params }: { params: Props["params"] }) {
  const { platform, username: rawUsername } = await params;
  if (!isPlatform(platform)) notFound();
  const username = decodeURIComponent(rawUsername);

  const result = await fetchReport(platform, username);
  if (!result.ok) {
    return (
      <Problem
        title={result.status === 404 ? "Player not found" : "We couldn't build this report"}
        message={result.message}
        hint={
          result.status === 404
            ? `Check the spelling, or try ${platform === "lichess" ? "Chess.com" : "Lichess"} instead.`
            : "Try again in a minute."
        }
      />
    );
  }
  if (result.report.empty) {
    return (
      <Problem
        title="No games to read"
        message={`${username} has no finished standard chess games on ${PLATFORM_NAMES[platform]}.`}
        hint="Play a few games and come back, or try your other account."
      />
    );
  }
  return <StyleReport report={result.report} />;
}

function Problem({ title, message, hint }: { title: string; message: string; hint: string }) {
  return (
    <div className="mt-16 max-w-xl">
      <h1 className="font-display text-3xl font-bold">{title}</h1>
      <p className="mt-3 text-lg">{message}</p>
      <p className="mt-1 text-muted">{hint}</p>
      <Link href="/" className="mt-6 inline-block rounded-lg bg-ink px-5 py-3 font-semibold text-paper">
        Try another username
      </Link>
    </div>
  );
}

// ------------------------------------------------------------------ the report

function Section({ title, note, children }: { title: string; note?: string; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="font-display text-2xl font-bold">{title}</h2>
      {note && <p className="mt-1 text-sm text-muted">{note}</p>}
      <div className="mt-4">{children}</div>
    </section>
  );
}

function SubHeading({ children }: { children: React.ReactNode }) {
  return <h3 className="mt-5 mb-1 text-sm font-semibold text-muted first:mt-0">{children}</h3>;
}

function listRatings(report: Report) {
  const parts = report.ratings.map((r) => `${r.speed.toLowerCase()} ${r.rating}`);
  if (parts.length === 0) return "";
  const text = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`;
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function StyleReport({ report }: { report: Report }) {
  const { player, sample, results, openings, endings, style, engine } = report;
  const site = PLATFORM_NAMES[player.platform];
  const ratings = listRatings(report);

  return (
    <article className="mt-12">
      {/* Hero: the player and their reflection */}
      <header>
        <p className="mb-3 text-muted">Style Report</p>
        <Mirror text={player.username} className="text-[clamp(2.75rem,11vw,7.5rem)]" />
        <p className="mt-2 max-w-2xl text-lg">
          {ratings ? `${ratings} on ${site}. ` : `On ${site}. `}
          Based on {sample.games} games from {sample.from} to {sample.to}, where you score{" "}
          <strong>{results.overall.score_pct}%</strong>.
        </p>
      </header>

      <section className="mt-12 max-w-2xl border-l-4 border-ink pl-5">
        <h2 className="sr-only">Your style</h2>
        <p className="font-display text-3xl font-bold sm:text-4xl">{style.label}.</p>
        <p className="mt-2 text-lg text-muted">{style.why}</p>
      </section>

      {report.train_first.length > 0 && (
        <section className="mt-14">
          <h2 className="font-display text-2xl font-bold">What to train first</h2>
          <ol className="mt-5 grid gap-6 md:grid-cols-3">
            {report.train_first.map((idea, i) => (
              <li key={idea.title} className="rounded-xl bg-ink p-5 text-paper">
                <span className="font-display text-4xl font-extrabold text-square" aria-hidden="true">
                  {i + 1}
                </span>
                <h3 className="mt-2 font-display text-xl font-bold">{idea.title}</h3>
                <p className="mt-2 text-sm text-paper/85">{idea.why}</p>
                <p className="mt-3 text-sm text-square">{idea.tip}</p>
              </li>
            ))}
          </ol>
        </section>
      )}

      <div className="mt-16 flex flex-wrap items-end justify-between gap-4 border-b-2 border-ink/10 pb-4">
        <h2 className="font-display text-3xl font-bold">The details</h2>
        <ScoreLegend />
      </div>

      <div className="mt-10 grid gap-x-16 gap-y-14 md:grid-cols-2">
        <Section title="Results">
          <SubHeading>By colour</SubHeading>
          <ScoreList buckets={results.by_color} />
          <SubHeading>By time control</SubHeading>
          <ScoreList buckets={results.by_speed} />
        </Section>

        <Section title="Stronger and weaker opponents" note="Rating difference at the start of the game.">
          <ScoreList buckets={report.opponents} empty="No rated games yet." />
          <SubHeading>By game length</SubHeading>
          <ScoreList buckets={report.length} />
        </Section>

        <Section title="Openings as White">
          <SubHeading>Your first move</SubHeading>
          <ScoreList buckets={openings.white_first_move} />
          <SubHeading>Most played openings</SubHeading>
          <ScoreList buckets={openings.as_white} empty="Not enough games yet." />
        </Section>

        <Section title="Openings as Black">
          <SubHeading>Against 1.e4</SubHeading>
          <ScoreList buckets={openings.black_vs_e4} />
          <SubHeading>Against 1.d4</SubHeading>
          <ScoreList buckets={openings.black_vs_d4} />
          <SubHeading>Most played openings</SubHeading>
          <ScoreList buckets={openings.as_black} empty="Not enough games yet." />
        </Section>

        <Section title="How your games end">
          <Endings title="When you lose" counts={endings.losses} total={endings.total_losses} />
          <Endings title="When you win" counts={endings.wins} total={results.overall.wins} />
          {results.overall.draws > 0 && (
            <Endings title="When you draw" counts={endings.draws} total={results.overall.draws} />
          )}
        </Section>

        <Section title="Habits" note="Counted from your own moves only.">
          <dl className="divide-y divide-ink/10">
            <Habit
              label="Castles"
              value={`${style.castled_pct}% of games`}
              detail={
                style.avg_castle_move
                  ? `Usually around move ${style.avg_castle_move}, kingside ${style.kingside_pct}% of the time.`
                  : undefined
              }
            />
            <Habit
              label="Early queen moves"
              value={`${style.early_queen_moves_per_game} per game`}
              detail="Queen moves in your first 10 moves."
            />
            <Habit label="Captures" value={`${style.capture_pct}% of moves`} />
            <Habit label="Checks" value={`${style.check_pct}% of moves`} />
          </dl>
        </Section>

        {engine && (
          <Section
            title="Engine check"
            note={`From ${engine.games} games you had analyzed on ${site}. Analyze more games there for sharper numbers.`}
          >
            <dl className="grid grid-cols-2 gap-x-6 gap-y-5 sm:grid-cols-3">
              <Stat label="Accuracy" value={engine.accuracy !== null ? `${engine.accuracy}%` : null} />
              <Stat label="Average centipawn loss" value={engine.acpl} />
              <Stat label="Blunders per game" value={engine.blunders_per_game} />
              <Stat label="Mistakes per game" value={engine.mistakes_per_game} />
              <Stat label="Inaccuracies per game" value={engine.inaccuracies_per_game} />
            </dl>
            {engine.phases.length > 0 && <BlunderPhases phases={engine.phases} />}
          </Section>
        )}
      </div>

      <footer className="mt-20 flex flex-wrap items-center justify-between gap-4 border-t-2 border-ink/10 pt-6 text-sm text-muted">
        <p>
          Games from {site}
          {player.profile_url && (
            <>
              {" "}
              (
              <a href={player.profile_url} className="underline" target="_blank" rel="noreferrer">
                profile
              </a>
              )
            </>
          )}
          . Updated at most once an hour.
        </p>
        <Link href="/" className="font-semibold text-ink underline">
          Look up another player
        </Link>
      </footer>
    </article>
  );
}

function Endings({ title, counts, total }: { title: string; counts: Count[]; total: number }) {
  if (total === 0) return null;
  return (
    <div className="mt-5 first:mt-0">
      <h3 className="text-sm font-semibold text-muted">
        {title} ({total} {total === 1 ? "game" : "games"})
      </h3>
      <ul className="mt-2 space-y-1.5">
        {counts.map((c) => (
          <li key={c.label} className="grid grid-cols-[minmax(0,9rem)_1fr_3.5rem] items-center gap-3">
            <span className="truncate text-sm">{endingName(c.label)}</span>
            <span className="h-2 rounded-[4px] bg-ink/70" style={{ width: `${c.pct ?? 0}%` }} aria-hidden="true" />
            <span className="text-right text-sm font-semibold">{c.pct}%</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Habit({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="py-3 first:pt-0">
      <div className="flex items-baseline justify-between gap-4">
        <dt className="font-medium">{label}</dt>
        <dd className="font-display text-xl font-bold">{value}</dd>
      </div>
      {detail && <p className="mt-0.5 text-sm text-muted">{detail}</p>}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string | number | null }) {
  if (value === null) return null;
  return (
    <div>
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="font-display text-3xl font-bold">{value}</dd>
    </div>
  );
}

function BlunderPhases({ phases }: { phases: NonNullable<Report["engine"]>["phases"] }) {
  const max = Math.max(...phases.map((p) => p.blunder_rate_pct ?? 0), 1);
  return (
    <div className="mt-8">
      <h3 className="text-sm font-semibold text-muted">Share of your moves that are blunders</h3>
      <ul className="mt-2 space-y-2">
        {phases.map((p) => (
          <li key={p.label} className="grid grid-cols-[minmax(0,9rem)_1fr_3.5rem] items-center gap-3">
            <span className="text-sm">{p.label}</span>
            <span
              className="h-3 rounded-r-[4px] bg-loss"
              style={{ width: `${((p.blunder_rate_pct ?? 0) / max) * 100}%` }}
              title={`${p.blunders} blunders in ${p.moves} moves`}
              aria-hidden="true"
            />
            <span className="text-right font-display text-lg font-bold">{p.blunder_rate_pct ?? "–"}%</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
