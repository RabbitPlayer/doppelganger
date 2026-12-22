import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import { Training } from "@/components/train/Training";
import type { Platform } from "@/lib/report";
import { getT } from "@/lib/serverLang";

type Props = PageProps<"/[lang]/train/[platform]/[username]">;

function isPlatform(value: string): value is Platform {
  return value === "lichess" || value === "chesscom";
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const name = decodeURIComponent((await params).username);
  const t = await getT();
  return {
    title: t(`Fix your mistakes: ${name} | Doppelganger`, `Работа над ошибками: ${name} | Doppelganger`),
    description: t(
      `Find a better move for the mistakes in ${name}'s real games, then prove it.`,
      `Найди ход лучше для ошибок из настоящих партий ${name}, а потом докажи, что он работает.`,
    ),
  };
}

export default function TrainPage({ params }: Props) {
  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-12">
      <SiteHeader />
      <Suspense>
        <Loader params={params} />
      </Suspense>
    </main>
  );
}

async function Loader({ params }: { params: Props["params"] }) {
  const { platform, username } = await params;
  if (!isPlatform(platform)) notFound();
  return <Training platform={platform} username={decodeURIComponent(username)} />;
}
