import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Mirror } from "@/components/Mirror";
import { TwinGame } from "@/components/twin/TwinGame";
import { type Platform, PLATFORM_NAMES } from "@/lib/report";
import { fetchTwinInfo } from "@/lib/twin";

type Props = PageProps<"/play/[platform]/[username]">;

function isPlatform(value: string): value is Platform {
  return value === "lichess" || value === "chesscom";
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { username } = await params;
  const name = decodeURIComponent(username);
  return {
    title: `Play ${name}'s twin | Doppelganger`,
    description: `A chess bot that opens like ${name} and plays at their rating.`,
  };
}

export default function PlayPage({ params }: Props) {
  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-12">
      <Link href="/" className="font-display text-lg font-bold">
        Doppelganger
      </Link>
      <Suspense fallback={<Loading />}>
        <PlayLoader params={params} />
      </Suspense>
    </main>
  );
}

function Loading() {
  return (
    <div className="mt-16 max-w-xl" role="status">
      <p className="font-display text-3xl font-bold">Building your twin…</p>
      <p className="mt-3 text-muted">
        We&apos;re reading your games to learn your openings. Big accounts can take up to a minute the first time. If nobody has visited for a couple of days, the
        server first needs about half a minute to wake up.
      </p>
      <div className="mt-6 h-1.5 w-48 overflow-hidden rounded-full bg-square">
        <div className="h-full w-1/3 animate-pulse rounded-full bg-ink" />
      </div>
    </div>
  );
}

async function PlayLoader({ params }: { params: Props["params"] }) {
  const { platform, username: raw } = await params;
  if (!isPlatform(platform)) notFound();
  const username = decodeURIComponent(raw);
  const result = await fetchTwinInfo(platform, username);

  if (!result.ok || result.info.empty) {
    return (
      <div className="mt-16 max-w-xl">
        <h1 className="font-display text-3xl font-bold">
          {result.ok ? "No games to learn from" : result.status === 404 ? "Player not found" : "We couldn't build this twin"}
        </h1>
        <p className="mt-3 text-lg">
          {result.ok
            ? `${username} has no finished standard chess games on ${PLATFORM_NAMES[platform]}.`
            : result.message}
        </p>
        <Link href="/" className="mt-6 inline-block rounded-lg bg-ink px-5 py-3 font-semibold text-paper">
          Try another username
        </Link>
      </div>
    );
  }

  const reportPath = `/report/${platform}/${encodeURIComponent(username)}`;
  return (
    <>
      <header className="mt-8">
        <p className="text-muted">Play your twin</p>
        <Mirror text={username} className="text-[clamp(2rem,7vw,4.5rem)]" />
        <p className="mt-1 max-w-2xl text-lg">
          A bot that plays like you. It plays the openings you play, using your {result.info.games} games on{" "}
          {PLATFORM_NAMES[platform]}, then plays like a human at your rating.{" "}
          <Link href={reportPath} className="underline">
            See your Style Report
          </Link>
        </p>
      </header>
      <TwinGame info={result.info} />
    </>
  );
}
