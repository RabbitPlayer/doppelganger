import { Mirror } from "@/components/Mirror";
import { SiteHeader } from "@/components/SiteHeader";
import { UsernameForm } from "@/components/UsernameForm";
import { getT } from "@/lib/serverLang";

export default async function Home() {
  const t = await getT();
  return (
    <div data-art="full" className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 pt-6">
      <SiteHeader logo={false} />
      <main className="flex flex-1 flex-col justify-center py-10">
        <Mirror text="Doppelganger" maxRem={6.4} />

        <div className="mt-4 max-w-xl space-y-4">
          <p className="heading-2xl sm:text-[calc(1.6rem*var(--heading-scale,1))]">
            {t("Beat the better version of yourself.", "Обыграй лучшую версию себя.")}
          </p>
          <p className="text-lg text-muted">
            {t(
              "Enter your username and we'll read your recent games: the openings you play, how you win, how you lose, and what to work on first. No sign-up.",
              "Введи свой ник, и мы изучим твои последние партии: какие дебюты ты играешь, как выигрываешь, как проигрываешь и что тренировать в первую очередь. Без регистрации.",
            )}
          </p>
        </div>

        <div className="mt-10">
          <UsernameForm />
        </div>
      </main>
    </div>
  );
}
