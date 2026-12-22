import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Mirror } from "@/components/Mirror";
import { SiteHeader } from "@/components/SiteHeader";
import { TwinGame } from "@/components/twin/TwinGame";
import { gamesRu } from "@/lib/i18n";
import { type Platform, PLATFORM_NAMES } from "@/lib/report";
import { getLang, getT } from "@/lib/serverLang";
import { fetchTwinInfo } from "@/lib/twin";

type Props = PageProps<"/[lang]/play/[platform]/[username]">;

function isPlatform(value: string): value is Platform {
  return value === "lichess" || value === "chesscom";
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { username } = await params;
  const name = decodeURIComponent(username);
  const t = await getT();
  return {
    title: t(`Play ${name}'s twin | Doppelganger`, `Двойник ${name} | Doppelganger`),
    description: t(
      `A chess bot that opens like ${name} and plays at their rating.`,
      `Шахматный бот, который играет дебюты как ${name} и с таким же рейтингом.`,
    ),
  };
}

export default function PlayPage({ params }: Props) {
  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-12">
      <SiteHeader />
      <Suspense fallback={<Loading />}>
        <PlayLoader params={params} />
      </Suspense>
    </main>
  );
}

async function Loading() {
  const t = await getT();
  return (
    <div className="mt-16 max-w-xl" role="status">
      <p className="heading-3xl">{t("Building your twin…", "Создаём твоего двойника…")}</p>
      <p className="mt-3 text-muted">
        {t(
          "We're reading your games to learn your openings. Big accounts can take up to a minute the first time. If nobody has visited for a couple of days, the server first needs about half a minute to wake up.",
          "Читаем твои партии, чтобы выучить твои дебюты. Если партий много, в первый раз это займёт до минуты. Если сюда пару дней никто не заходил, серверу сначала нужно около полминуты, чтобы проснуться.",
        )}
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
  const t = await getT();
  const result = await fetchTwinInfo(platform, username, await getLang());

  if (!result.ok || result.info.empty) {
    return (
      <div className="mt-16 max-w-xl">
        <h1 className="heading-3xl">
          {result.ok
            ? t("No games to learn from", "Нет партий, по которым можно учиться")
            : result.status === 404
              ? t("Player not found", "Игрок не найден")
              : t("We couldn't build this twin", "Не получилось создать двойника")}
        </h1>
        <p className="mt-3 text-lg">
          {result.ok
            ? t(
                `${username} has no finished standard chess games on ${PLATFORM_NAMES[platform]}.`,
                `У игрока ${username} нет законченных партий в обычные шахматы на ${PLATFORM_NAMES[platform]}.`,
              )
            : result.message}
        </p>
        <Link href="/" className="mt-6 inline-block rounded-lg bg-action px-5 py-3 font-semibold text-on-action">
          {t("Try another username", "Попробовать другой ник")}
        </Link>
      </div>
    );
  }

  const reportPath = `/report/${platform}/${encodeURIComponent(username)}`;
  return (
    <>
      <header className="mt-8">
        <p className="text-muted">{t("Play your twin", "Сыграй с двойником")}</p>
        <Mirror text={username} maxRem={3.5} />
        <p className="mt-1 max-w-2xl text-lg">
          {t(
            `A bot that plays like you. It plays the openings you play, using your ${result.info.games} games on ${PLATFORM_NAMES[platform]}, then plays like a human at your rating.`,
            `Бот, который играет как ты. Дебюты он берёт из твоих партий на ${PLATFORM_NAMES[platform]} (${gamesRu(result.info.games)}), а дальше играет как человек с твоим рейтингом.`,
          )}{" "}
          <Link href={reportPath} className="underline">
            {t("See your Style Report", "Открыть отчёт о стиле")}
          </Link>
          {" · "}
          <Link href={`/train/${platform}/${encodeURIComponent(username)}`} className="underline">
            {t("Fix your mistakes", "Работа над ошибками")}
          </Link>
        </p>
      </header>
      <TwinGame info={result.info} />
    </>
  );
}
