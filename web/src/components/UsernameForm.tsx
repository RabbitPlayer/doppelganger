"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useT } from "./Language";

const PLATFORMS = [
  { id: "lichess", label: "Lichess" },
  { id: "chesscom", label: "Chess.com" },
] as const;

export function UsernameForm() {
  const router = useRouter();
  const t = useT();
  const [platform, setPlatform] = useState<"lichess" | "chesscom">("lichess");
  const [username, setUsername] = useState("");
  const [pending, setPending] = useState(false);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const name = username.trim();
    if (!name) return;
    setPending(true);
    router.push(`/report/${platform}/${encodeURIComponent(name)}`);
  }

  return (
    <form onSubmit={submit} className="w-full max-w-md space-y-4">
      <fieldset>
        <legend className="mb-2 text-sm text-muted">{t("Where do you play?", "Где ты играешь?")}</legend>
        <div className="inline-flex rounded-full bg-square p-1">
          {PLATFORMS.map((p) => (
            <label
              key={p.id}
              className={`cursor-pointer rounded-full px-5 py-2 text-sm font-semibold transition-colors has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-win ${
                platform === p.id ? "bg-action text-on-action" : "text-ink"
              }`}
            >
              <input
                type="radio"
                name="platform"
                value={p.id}
                checked={platform === p.id}
                onChange={() => setPlatform(p.id)}
                className="sr-only"
              />
              {p.label}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="flex flex-col gap-3 sm:flex-row">
        <label className="sr-only" htmlFor="username">
          {t("Username", "Ник")}
        </label>
        <input
          id="username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          placeholder={t("Your username", "Твой ник")}
          autoComplete="off"
          autoCapitalize="off"
          spellCheck={false}
          required
          pattern="[A-Za-z0-9_\-]{2,30}"
          title={t("2 to 30 letters, numbers, - or _", "От 2 до 30 латинских букв, цифр, - или _")}
          className="min-w-0 flex-1 rounded-lg border-2 border-ink/20 bg-card px-4 py-3 text-lg focus:border-ink focus:outline-none"
        />
        <button
          type="submit"
          disabled={pending}
          className="rounded-lg bg-action px-6 py-3 font-semibold text-on-action hover:bg-action/90 disabled:opacity-60"
        >
          {pending ? t("Building…", "Готовим…") : t("Build my report", "Построить отчёт")}
        </button>
      </div>
    </form>
  );
}
