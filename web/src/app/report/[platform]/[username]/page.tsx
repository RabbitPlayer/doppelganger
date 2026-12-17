import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { BrilliantMoves } from "@/components/BrilliantMoves";
import { Mirror } from "@/components/Mirror";
import { ScoreLegend, ScoreList } from "@/components/ScoreBar";
import { ShareCard } from "@/components/ShareCard";
import { mainSpeed } from "@/lib/card";
import { type Count, endingName, fetchReport, type Platform, PLATFORM_NAMES, type Report } from "@/lib/report";

type Props = PageProps<"/report/[platform]/[username]">;

function isPlatform(value: string): value is Platform {
  return value === "lichess" || value === "chesscom";
}

/** The ?card= choice from a shared link, e.g. "blitz", if it looks like a time control. */
function cardChoice(value: string | string[] | undefined): string | null {
  return typeof value === "string" && /^[a-z]{3,12}$/.test(value) ? value : null;
}

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const { platform, username } = await params;
  const card = cardChoice((await searchParams).card);
  const name = decodeURIComponent(username);
  const site = isPlatform(platform) ? PLATFORM_NAMES[platform] : "";
  const metadata: Metadata = {
    title: `${name}'s Style Report | Doppelganger`,
    description: `How ${name} plays on ${site}: openings, results, habits and what to train first.`,
    twitter: { card: "summary_large_image" },
  };
  // A link shared with ?card=blitz previews the card with the blitz rating.
  // Without it, the default card from opengraph-image.tsx is used.
  if (card && isPlatform(platform)) {
    const image = { url: `/report/${platform}/${username}/card?speed=${card}`, width: 1200, height: 630 };
    metadata.openGraph = { images: [image] };
    metadata.twitter = { card: "summary_large_image", images: [image] };
  }
  return metadata;
}

export default function ReportPage({ params, searchParams }: Props) {
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-10 sm:py-14">
      <Link href="/" className="font-display text-lg font-bold">
        Doppelganger
      </Link>
      <Suspense fallback={<Loading />}>
        <ReportLoader params={params} searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

function Loading() {
  return (
    <div className="mt-16 max-w-xl" role="status">
      <p className="font-display text-3xl font-bold">Reading your games…</p>
      <p className="mt-3 text-muted">
        We&apos;re downloading your recent games and counting your habits. Big accounts can take up to a minute. If nobody has visited for a couple of days, the server first needs
        about half a minute to wake up.
      </p>
      <div className="mt-6 h-1.5 w-48 overflow-hidden rounded-full bg-square">
        <div className="h-full w-1/3 animate-pulse rounded-full bg-ink" />
      </div>
    </div>
  );
}

async function ReportLoader({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  const { platform, username: rawUsername } = await params;
  const card = cardChoice((await searchParams).card);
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
  return <StyleReport report={result.report} card={card} />;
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

function SubHeading({ children, explain }: { children: React.ReactNode; explain?: string }) {
  return (
    <div className="mt-6 mb-2 first:mt-0">
      <h3 className="text-sm font-semibold text-muted">{children}</h3>
      {explain && <p className="text-sm text-ink/80">{explain}</p>}
    </div>
  );
}

// Plain-English lines shown under specific numbers, keyed by the row label the backend sends.
const OPPONENT_HINTS: Record<string, string> = {
  "50+ points higher": "How you do against people rated at least 50 points above you.",
  "Within 50 points": "How you do against people at about your level.",
  "50+ points lower": "How you do against people rated at least 50 points below you. You should win most of these.",
};
const LENGTH_HINTS: Record<string, string> = {
  "Up to 30 moves": "Short games are usually decided by an early trap or a big blunder.",
  "31–60 moves": "Most games end here, in the middlegame or early endgame.",
  "Over 60 moves": "Long games usually come down to the endgame and the clock.",
};
const SPEED_HINTS: Record<string, string> = {
  Bullet: "The fastest games: about 1 to 2 minutes each.",
  Blitz: "Fast games: about 3 to 5 minutes each.",
  Rapid: "Slower games: 10 minutes or more each, more time to think.",
  Classical: "Long games: 30 minutes or more each.",
  Daily: "Correspondence: a day or more per move.",
};
const COLOR_HINTS: Record<string, string> = {
  White: "Games where you had the white pieces and moved first.",
  Black: "Games where you had the black pieces and moved second.",
};
const LOSS_HINTS: Record<string, string> = {
  time: "Your clock ran out.",
  resign: "You gave up the game.",
  mate: "You got checkmated.",
  abandoned: "You left the game before it finished.",
};
const DRAW_HINTS: Record<string, string> = {
  "draw-agreed": "You and your opponent agreed to a draw.",
  repetition: "The same position came up three times, which is a draw.",
  stalemate: "One side had no legal move but wasn't in check, which is a draw.",
  "insufficient-material": "Neither side had enough pieces left to checkmate.",
  "50-move-rule": "50 moves each passed with no capture or pawn move.",
  "timeout-vs-insufficient": "A clock ran out, but the other side couldn't have checkmated anyway.",
};
const WIN_HINTS: Record<string, string> = {
  time: "Your opponent's clock ran out.",
  resign: "Your opponent gave up.",
  mate: "You checkmated them.",
  abandoned: "Your opponent left the game.",
};

/** Smaller heading for long usernames, so the name stays on one line even on a phone. */
function heroSize(name: string) {
  if (name.length <= 10) return "text-[clamp(2.75rem,11vw,7.5rem)]";
  if (name.length <= 16) return "text-[clamp(2rem,8vw,6rem)]";
  return "text-[clamp(1.25rem,5.2vw,4.25rem)]";
}

function listRatings(report: Report) {
  const parts = report.ratings.map((r) => `${r.speed.toLowerCase()} ${r.rating}`);
  if (parts.length === 0) return "";
  const text = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`;
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function StyleReport({ report, card }: { report: Report; card: string | null }) {
  const { player, sample, results, openings, endings, style, engine } = report;
  const site = PLATFORM_NAMES[player.platform];
  const ratings = listRatings(report);
  const reportPath = `/report/${player.platform}/${encodeURIComponent(player.username)}`;
  const initialSpeed = report.ratings.find((r) => r.speed.toLowerCase() === card)?.speed ?? null;

  return (
    <article className="mt-12">
      {/* Hero: the player and their reflection */}
      <header>
        <p className="mb-3 text-muted">Style Report</p>
        <Mirror text={player.username} className={heroSize(player.username)} />
        <p className="mt-2 max-w-2xl text-lg">
          {ratings ? `${ratings} on ${site}. ` : `On ${site}. `}
          Based on {sample.games} games from {sample.from} to {sample.to}, where you score{" "}
          <strong>{results.overall.score_pct}%</strong>.
        </p>
        <p className="mt-1 max-w-2xl text-sm text-ink/80">
          Your rating goes up when you win and down when you lose, so it shows how strong you are right now. Your
          score counts a win as 1 point and a draw as half, so 50% means you win as often as you lose.
        </p>
      </header>

      {report.summary?.length > 0 && (
        <section className="mt-12 max-w-2xl border-l-4 border-ink pl-5">
          <h2 className="font-display text-2xl font-bold">Your style in 3 sentences</h2>
          <div className="mt-3 space-y-3 text-lg leading-relaxed">
            {report.summary.map((sentence) => (
              <p key={sentence}>{sentence}</p>
            ))}
          </div>
        </section>
      )}

      {report.train_first.length > 0 && (
        <section className="mt-14">
          <h2 className="font-display text-2xl font-bold">
            Your top {report.train_first.length === 1 ? "thing" : `${report.train_first.length} things`} to train
          </h2>
          <p className="mt-1 text-ink/80">The biggest leaks in your games, most important first.</p>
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

      <BrilliantMoves platform={player.platform} username={player.username} />

      <section className="mt-14 flex flex-col gap-5 rounded-2xl border-2 border-ink p-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="max-w-xl">
          <h2 className="font-display text-2xl font-bold">Play your twin</h2>
          <p className="mt-1 text-ink/80">
            A bot that plays your openings, move for move, then plays like a human at your rating. Beat it, then try
            the +100 and +200 versions of yourself.
          </p>
        </div>
        <Link
          href={`/play/${player.platform}/${encodeURIComponent(player.username)}`}
          className="shrink-0 self-start rounded-lg bg-ink px-6 py-3 font-semibold text-paper hover:bg-ink/90 sm:self-center"
        >
          Play your twin
        </Link>
      </section>

      <ShareCard
        reportPath={reportPath}
        ratings={report.ratings}
        defaultSpeed={mainSpeed(report)}
        initialSpeed={initialSpeed}
        alt={`Style Report card for ${player.username}: ${style.label}`}
      />

      <div className="mt-16 flex flex-wrap items-end justify-between gap-4 border-b-2 border-ink/10 pb-4">
        <h2 className="font-display text-3xl font-bold">The details</h2>
        <ScoreLegend />
      </div>
      <p className="mt-4 max-w-2xl text-ink/80">
        <strong className="text-ink">How to read the bars:</strong> the percentage is your score. A win counts as 1
        point, a draw as half a point. 50% means you win as often as you lose; above 50% is good.
      </p>

      <div className="mt-10 grid gap-x-16 gap-y-14 md:grid-cols-2">
        <Section title="Results">
          <SubHeading>By colour</SubHeading>
          <ScoreList buckets={results.by_color} hints={COLOR_HINTS} />
          <SubHeading explain="How well you do in each speed of game.">By time control</SubHeading>
          <ScoreList buckets={results.by_speed} hints={SPEED_HINTS} />
        </Section>

        <Section
          title="Stronger and weaker opponents"
          note="Ratings are compared at the start of each game."
        >
          <ScoreList buckets={report.opponents} empty="No rated games yet." hints={OPPONENT_HINTS} />
          <SubHeading explain="Counted in your moves plus your opponent's moves, so 30 moves means 30 each.">
            By game length
          </SubHeading>
          <ScoreList buckets={report.length} hints={LENGTH_HINTS} />
        </Section>

        <Section title="Openings as White">
          <SubHeading explain="The very first move you play with white, and how you score after it.">
            Your first move
          </SubHeading>
          <ScoreList buckets={openings.white_first_move} empty="Not enough games yet." />
          <SubHeading explain="The openings your games turned into most often, and your score in each.">
            Most played openings
          </SubHeading>
          <ScoreList buckets={openings.as_white} empty="Not enough games yet." />
        </Section>

        <Section title="Openings as Black">
          <SubHeading explain="Your usual reply when White starts by moving the king's pawn two squares.">
            Against 1.e4
          </SubHeading>
          <ScoreList buckets={openings.black_vs_e4} empty="Not enough games yet." />
          <SubHeading explain="Your usual reply when White starts by moving the queen's pawn two squares.">
            Against 1.d4
          </SubHeading>
          <ScoreList buckets={openings.black_vs_d4} empty="Not enough games yet." />
          <SubHeading explain="The openings your games turned into most often, and your score in each.">
            Most played openings
          </SubHeading>
          <ScoreList buckets={openings.as_black} empty="Not enough games yet." />
        </Section>

        <Section title="How your games end" note="The percentages show what share of those games ended each way.">
          <Endings title="When you lose" counts={endings.losses} total={endings.total_losses} hints={LOSS_HINTS} />
          <Endings title="When you win" counts={endings.wins} total={results.overall.wins} hints={WIN_HINTS} />
          {results.overall.draws > 0 && (
            <Endings title="When you draw" counts={endings.draws} total={results.overall.draws} hints={DRAW_HINTS} />
          )}
        </Section>

        <Section title="Habits" note="Counted from your own moves only.">
          <dl className="divide-y divide-ink/10">
            <Habit
              label="Castles"
              value={`${style.castled_pct}% of games`}
              detail={
                "How often you castle, the move that tucks your king away safely." +
                (style.avg_castle_move
                  ? ` You usually do it around move ${style.avg_castle_move}, on the kingside ${style.kingside_pct}% of the time.`
                  : "")
              }
            />
            <Habit
              label="Early queen moves"
              value={`${style.early_queen_moves_per_game} per game`}
              detail="How often you move your queen in your first 10 moves. Bringing it out early can get it chased around."
            />
            <Habit
              label="Captures"
              value={`${style.capture_pct}% of moves`}
              detail="How often your move takes one of your opponent's pieces. Around 20–25% is normal."
            />
            <Habit
              label="Checks"
              value={`${style.check_pct}% of moves`}
              detail="How often your move attacks the enemy king. Higher means a more attacking style."
            />
          </dl>
        </Section>

        {engine && (
          <Section
            title="Engine check"
            note={`A chess computer checked ${engine.games} of your games on ${site}. Ask ${site} to analyze more games for sharper numbers.`}
          >
            <dl className="grid grid-cols-1 gap-x-6 gap-y-5 sm:grid-cols-2">
              <Stat
                label="Accuracy"
                value={engine.accuracy !== null ? `${engine.accuracy}%` : null}
                explain="How close your moves were to the computer's best moves. 100% would be perfect."
              />
              <Stat
                label="Average centipawn loss"
                value={engine.acpl}
                explain="How much you give away per move compared with the best move, in hundredths of a pawn. Lower is better."
              />
              <Stat
                label="Blunders per game"
                value={engine.blunders_per_game}
                explain="A blunder is a bad move that throws away a lot, like losing a piece or the game."
              />
              <Stat
                label="Mistakes per game"
                value={engine.mistakes_per_game}
                explain="A mistake is smaller than a blunder but still costs you real chances."
              />
              <Stat
                label="Inaccuracies per game"
                value={engine.inaccuracies_per_game}
                explain="An inaccuracy is a slightly weaker move than the best one."
              />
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

function Endings({
  title,
  counts,
  total,
  hints = {},
}: {
  title: string;
  counts: Count[];
  total: number;
  hints?: Record<string, string>;
}) {
  if (total === 0) return null;
  return (
    <div className="mt-6 first:mt-0">
      <h3 className="text-sm font-semibold text-muted">
        {title} ({total} {total === 1 ? "game" : "games"})
      </h3>
      <ul className="mt-2 space-y-2">
        {counts.map((c) => (
          <li key={c.label} className="grid grid-cols-[minmax(0,9rem)_1fr_3.5rem] items-center gap-x-3">
            <span className="truncate text-sm">{endingName(c.label)}</span>
            <span className="h-2 rounded-[4px] bg-ink/70" style={{ width: `${c.pct ?? 0}%` }} aria-hidden="true" />
            <span className="text-right text-sm font-semibold">{c.pct}%</span>
            {hints[c.label] && <span className="col-span-3 text-sm text-ink/80">{hints[c.label]}</span>}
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
      {detail && <p className="mt-0.5 text-sm text-ink/80">{detail}</p>}
    </div>
  );
}

function Stat({ label, value, explain }: { label: string; value: string | number | null; explain: string }) {
  if (value === null) return null;
  return (
    <div>
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="font-display text-3xl font-bold">{value}</dd>
      <dd className="text-sm text-ink/80">{explain}</dd>
    </div>
  );
}

function BlunderPhases({ phases }: { phases: NonNullable<Report["engine"]>["phases"] }) {
  const max = Math.max(...phases.map((p) => p.blunder_rate_pct ?? 0), 1);
  return (
    <div className="mt-8">
      <h3 className="text-sm font-semibold text-muted">Share of your moves that are blunders</h3>
      <p className="text-sm text-ink/80">
        Which part of the game your blunders happen in. The longest bar is where to be most careful.
      </p>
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
