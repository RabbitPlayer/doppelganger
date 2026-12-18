import { Mirror } from "@/components/Mirror";
import { UsernameForm } from "@/components/UsernameForm";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center px-6 py-16">
      <Mirror text="Doppelganger" maxRem={6.4} />

      <div className="mt-4 max-w-xl space-y-4">
        <p className="heading-2xl sm:text-[1.6rem]">Beat the better version of yourself.</p>
        <p className="text-lg text-muted">
          Enter your username and we&apos;ll read your recent games: the openings you play, how you win, how you lose,
          and what to work on first. No sign-up.
        </p>
      </div>

      <div className="mt-10">
        <UsernameForm />
      </div>
    </main>
  );
}
