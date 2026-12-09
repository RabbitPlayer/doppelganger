"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

const PLATFORMS = [
  { id: "lichess", label: "Lichess" },
  { id: "chesscom", label: "Chess.com" },
] as const;

export function UsernameForm() {
  const router = useRouter();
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
        <legend className="mb-2 text-sm text-muted">Where do you play?</legend>
        <div className="inline-flex rounded-full bg-square p-1">
          {PLATFORMS.map((p) => (
            <label
              key={p.id}
              className={`cursor-pointer rounded-full px-5 py-2 text-sm font-semibold transition-colors has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-win ${
                platform === p.id ? "bg-ink text-paper" : "text-ink"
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
          Username
        </label>
        <input
          id="username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          placeholder="Your username"
          autoComplete="off"
          autoCapitalize="off"
          spellCheck={false}
          required
          pattern="[A-Za-z0-9_\-]{2,30}"
          title="2 to 30 letters, numbers, - or _"
          className="min-w-0 flex-1 rounded-lg border-2 border-ink/20 bg-white px-4 py-3 text-lg focus:border-ink focus:outline-none"
        />
        <button
          type="submit"
          disabled={pending}
          className="rounded-lg bg-ink px-6 py-3 font-semibold text-paper hover:bg-ink/90 disabled:opacity-60"
        >
          {pending ? "Building…" : "Build my report"}
        </button>
      </div>
    </form>
  );
}
