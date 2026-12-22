"use client";

import { Chess, type Square } from "chess.js";
import { useEffect, useRef, useState } from "react";

import { gameInProgress } from "@/lib/gameInProgress";
import { type Lang, withLang } from "@/lib/i18n";
import { speedName } from "@/lib/labels";
import { type Platform, PLATFORM_NAMES } from "@/lib/report";
import { moveSound, playSound } from "@/lib/sounds";
import { HOLD_MOVES, type Mistake } from "@/lib/training";

import { useLang, useT } from "../Language";
import { SoundButton } from "../SoundButton";
import { PlayBoard } from "../twin/PlayBoard";

const BOT_PAUSE_MS = 450; // the bot answers at once; a short pause feels more like a person
const WRONG_PAUSE_MS = 700; // a wrong try stays on the board this long, then the piece goes back
const WRONG_TRIES_FOR_HINT = 2;

type Reply = { uci: string; san: string };
type TryAnswer = {
  verdict: "good" | "better" | "mistake" | "same";
  message: string;
  outcome: null | "go" | "passed" | "stopped";
  reply: Reply | null;
  token: string | null;
};
type MoveAnswer = { outcome: "go" | "passed" | "stopped"; kept: number; message: string | null; reply: Reply | null; token: string | null };
type Phase = "find" | "hold" | "stopped" | "passed";
type Position = { fen: string; line: string[]; lastMove?: string; token: string | null }; // `line`: the whole game so far

type Props = {
  platform: Platform;
  username: string;
  mistake: Mistake;
  number: number;
  total: number;
  back: string | null; // when it comes back ("in 3 days"), once it's finished
  onFinished: (fixed: boolean) => void;
  onNext: () => void;
  onSkip: (tried: boolean) => void;
  onGone: () => void; // the server doesn't know this mistake any more
};

function wait(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
function push(fen: string, uci: string) {
  const board = new Chess(fen);
  const move = board.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci.slice(4) || undefined });
  return { fen: board.fen(), san: move.san };
}
function playedOn(seconds: number, lang: Lang): string {
  return new Date(seconds * 1000).toLocaleDateString(lang === "ru" ? "ru-RU" : "en-GB", { day: "numeric", month: "long" });
}

class Gone extends Error {}

/** One mistake: 1. find a better move, 2. keep the position for 5 moves against a bot at your opponent's rating. */
export function MistakeTrainer({ platform, username, mistake, number, total, back, onFinished, onNext, onSkip, onGone }: Props) {
  const lang = useLang();
  const t = useT();
  const you = mistake.color === "white" ? "w" : "b";
  const start: Position = { fen: mistake.fen, line: mistake.moves, lastMove: mistake.moves.at(-1), token: null };

  const [phase, setPhase] = useState<Phase>("find");
  const [busy, setBusy] = useState(false);
  const [position, setPosition] = useState(start);
  const [message, setMessage] = useState<{ text: string; tone: "good" | "bad" | "plain" } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [wrong, setWrong] = useState(0);
  const [hint, setHint] = useState<Reply | null>(null); // "Show me a move"
  const [fix, setFix] = useState<string | null>(null); // the better move you found
  const [kept, setKept] = useState(0);
  const [failed, setFailed] = useState(false); // step 2 had to be started again
  const [fixed, setFixed] = useState(false);
  const [gone, setGone] = useState(false);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  // The RU / EN switch asks before it ends an attempt.
  const underWay = phase === "hold" || busy;
  useEffect(() => {
    gameInProgress.current = underWay;
    return () => {
      gameInProgress.current = false;
    };
  }, [underWay]);

  async function call<Answer>(step: "try" | "show" | "move", body: object): Promise<Answer> {
    const { speed, my_rating, opp_rating, moves, uci, token } = mistake;
    const response = await fetch(withLang(`/api/train/${platform}/${encodeURIComponent(username)}/${step}`, lang), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mistake: { speed, my_rating, opp_rating, moves, uci, token }, ...body }),
    });
    const data = await response.json();
    if (response.status === 403) throw new Gone(data.detail);
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : undefined);
    return data as Answer;
  }

  function problem(err: unknown, goBackTo: Position) {
    if (!alive.current) return;
    setPosition(goBackTo); // the move is taken back, so you can play it again
    if (err instanceof Gone) {
      setGone(true);
      onGone();
    }
    const fallback = t("Couldn't check that move. Please try again.", "Не получилось проверить ход. Попробуй ещё раз.");
    setError(err instanceof Error && err.message && !(err instanceof TypeError || err instanceof SyntaxError) ? err.message : fallback);
  }

  function pass(clean: boolean) {
    setPhase("passed");
    setFixed(clean);
    if (clean) playSound("win", 0.15);
    onFinished(clean);
  }

  /** The bot's answer lands on the board. */
  async function answered(after: Position, reply: Reply, token: string | null) {
    await wait(BOT_PAUSE_MS);
    if (!alive.current) return false;
    const next = push(after.fen, reply.uci);
    playSound(moveSound(next.san));
    setPosition({ fen: next.fen, line: [...after.line, reply.uci], lastMove: reply.uci, token });
    return true;
  }

  /** Step 1: is this move better? A good one goes straight on to step 2. */
  async function find(uci: string, again = false) {
    const moved = push(mistake.fen, uci);
    const after: Position = { fen: moved.fen, line: [...mistake.moves, uci], lastMove: uci, token: null };
    playSound(moveSound(moved.san));
    setBusy(true);
    setError(null);
    setMessage(null);
    setPosition(after);
    try {
      const answer = await call<TryAnswer>("try", { move: uci });
      if (!alive.current) return;
      if (answer.outcome === null) {
        setMessage({ text: `${moved.san}: ${answer.message}`, tone: answer.verdict === "better" ? "plain" : "bad" });
        if (answer.verdict !== "better") setWrong((n) => n + 1);
        await wait(WRONG_PAUSE_MS);
        if (alive.current) setPosition(start);
        return;
      }
      setFix(uci);
      setKept(0);
      if (!again) setMessage({ text: `${moved.san}: ${answer.message}`, tone: "good" });
      if (answer.reply && !(await answered(after, answer.reply, answer.token))) return;
      if (answer.outcome === "passed") pass(!again && !failed && !hint && wrong <= 1);
      else if (answer.outcome === "stopped") stop(answer.message);
      else setPhase("hold");
    } catch (err) {
      problem(err, again ? position : start);
    } finally {
      if (alive.current) setBusy(false);
    }
  }

  function stop(why: string | null) {
    setPhase("stopped");
    setFailed(true);
    setMessage(why ? { text: why, tone: "bad" } : null);
  }

  /** Step 2: one more move. */
  async function hold(uci: string) {
    const moved = push(position.fen, uci);
    const after: Position = { fen: moved.fen, line: [...position.line, uci], lastMove: uci, token: null };
    playSound(moveSound(moved.san));
    setBusy(true);
    setError(null);
    setMessage(null);
    setPosition(after);
    try {
      const answer = await call<MoveAnswer>("move", { moves: after.line, token: position.token });
      if (!alive.current) return;
      setKept(answer.kept);
      if (answer.reply && !(await answered(after, answer.reply, answer.token))) return;
      if (answer.outcome === "passed") pass(!failed && !hint && wrong <= 1);
      else if (answer.outcome === "stopped") stop(answer.reply ? answer.message : `${moved.san}: ${answer.message ?? ""}`);
    } catch (err) {
      problem(err, position);
    } finally {
      if (alive.current) setBusy(false);
    }
  }

  async function show() {
    setBusy(true);
    setError(null);
    try {
      const move = await call<Reply>("show", {});
      if (alive.current) setHint(move);
    } catch (err) {
      problem(err, start);
    } finally {
      if (alive.current) setBusy(false);
    }
  }

  const canMove = !busy && !gone && (phase === "find" || phase === "hold");
  const arrows =
    phase === "find" && !busy
      ? [
          { startSquare: mistake.uci.slice(0, 2), endSquare: mistake.uci.slice(2, 4), color: "var(--arrow-yours)" },
          ...(hint ? [{ startSquare: hint.uci.slice(0, 2), endSquare: hint.uci.slice(2, 4), color: "var(--arrow-better)" }] : []),
        ]
      : [];
  const result =
    mistake.score === 1 ? t("you won this game", "победа") : mistake.score === 0 ? t("you lost this game", "поражение") : t("this game was a draw", "ничья");
  const tone = { good: "text-win", bad: "text-loss", plain: "text-ink" };
  const tried = wrong > 0 || hint !== null || failed;

  return (
    <div className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,560px)_minmax(0,1fr)] lg:gap-8">
      <div className="w-full max-w-[560px] min-w-0">
        <PlayBoard
          id="train-board"
          fen={position.fen}
          orientation={mistake.color}
          you={you}
          canMove={canMove}
          onMove={(from: Square, to: Square, promotion?: string) => {
            const uci = `${from}${to}${promotion ?? ""}`;
            void (phase === "find" ? find(uci) : hold(uci));
          }}
          lastMove={position.lastMove}
          arrows={arrows}
        />
      </div>

      <section id="trainer" data-phase={gone ? "gone" : phase} data-busy={busy} data-fen={position.fen} data-mistake={mistake.id} className="min-w-0 max-w-xl space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="heading-2xl">{t(`Mistake ${number} of ${total}`, `Ошибка ${number} из ${total}`)}</h2>
            <p className="text-sm text-muted">
              {speedName(mistake.speed, t)}, {playedOn(mistake.played_at, lang)}, {t(`move ${mistake.move_number}`, `ход ${mistake.move_number}`)}, {result}.{" "}
              <a href={mistake.url} target="_blank" rel="noreferrer" className="font-semibold text-ink underline">
                {t("See the game on", "Открыть партию на")} {PLATFORM_NAMES[platform]}
              </a>
            </p>
          </div>
          <SoundButton />
        </div>

        <div>
          <p className="text-lg leading-snug">
            {t("You played", "Твой ход:")} <strong>{mistake.san}</strong>. {mistake.text[lang]}
          </p>
          <p className="mt-1 text-sm text-ink/80">
            {t(
              `Your winning chances went from ${Math.round(mistake.win_before)}% to ${Math.round(mistake.win_after)}%: how often a player with your rating would win from there.`,
              `Твои шансы на победу: было ${Math.round(mistake.win_before)}%, стало ${Math.round(mistake.win_after)}%. Так часто игрок с твоим рейтингом выигрывал бы из этой позиции.`,
            )}
          </p>
        </div>

        <ol className="space-y-2">
          <Step n={1} active={phase === "find"} done={phase !== "find"}>
            {t("Find a better move", "Найди ход лучше")}
          </Step>
          <Step n={2} active={phase === "hold" || phase === "stopped"} done={phase === "passed"}>
            <span className="flex flex-wrap items-center gap-x-3">
              {t(`Keep the position for ${HOLD_MOVES} moves`, `Удержи позицию ${HOLD_MOVES} ходов`)}
              <span role="img" aria-label={t(`${kept} of ${HOLD_MOVES} moves done`, `Сделано ходов: ${kept} из ${HOLD_MOVES}`)} className="flex gap-1">
                {Array.from({ length: HOLD_MOVES }, (_, i) => (
                  <span key={i} className={`size-3 rounded-full border-2 border-win ${i < kept ? "bg-win" : ""}`} />
                ))}
              </span>
            </span>
          </Step>
        </ol>

        <div aria-live="polite" className="min-h-24 space-y-2">
          {message && <p className={`font-semibold ${tone[message.tone]}`}>{message.text}</p>}
          {phase === "find" && !busy && !gone && (
            <p>
              {hint
                ? t(
                    `Try ${hint.san}: a player rated 200 points above you would likely find it. Play it on the board.`,
                    `Попробуй ${hint.san}: такой ход, скорее всего, нашёл бы игрок с рейтингом на 200 выше. Сыграй его на доске.`,
                  )
                : t("Your move. Any good move counts, not just the best one.", "Твой ход. Подойдёт любой хороший ход, не только самый лучший.")}
            </p>
          )}
          {phase === "hold" && !busy && (
            <p>
              {t(
                `Your move. The bot plays like a human rated ${mistake.opp_rating}, the same as your opponent. Small slips are fine, a mistake isn't.`,
                `Твой ход. Бот играет как человек с рейтингом ${mistake.opp_rating}, как у твоего соперника. Мелкие неточности не страшны, а вот ошибаться нельзя.`,
              )}
            </p>
          )}
          {phase === "passed" && (
            <p id="trainer-result" data-fixed={fixed}>
              <strong className={fixed ? "text-win" : ""}>{fixed ? t("Fixed!", "Исправлено!") : t("You did it, with some help.", "Получилось, но не с первого раза.")}</strong>{" "}
              {back
                ? t(`We'll check it again ${back}.`, `Вернёмся к этой ошибке ${back}.`)
                : t("That's three times in a row, so this one is done.", "Это третий раз подряд, так что она больше не вернётся.")}
            </p>
          )}
          {error && <p className="rounded-lg border-2 border-loss/40 bg-loss/5 p-3 text-sm">{error}</p>}
        </div>

        <div className="flex flex-wrap gap-2">
          {phase === "find" && wrong >= WRONG_TRIES_FOR_HINT && !hint && !gone && (
            <Button onClick={() => void show()} disabled={busy}>{t("Show me a move", "Покажи ход")}</Button>
          )}
          {phase === "stopped" && fix && !gone && (
            <Button onClick={() => void find(fix, true)} disabled={busy}>{t("Try this part again", "Попробовать этот шаг ещё раз")}</Button>
          )}
          {phase === "passed" || gone ? (
            <Button onClick={onNext}>{number < total ? t("Next mistake", "Следующая ошибка") : t("Finish", "Закончить")}</Button>
          ) : (
            <Button onClick={() => onSkip(tried)} disabled={busy} quiet>{t("Skip", "Пропустить")}</Button>
          )}
        </div>
        {tried && phase !== "passed" && !gone && (
          <p className="text-sm text-muted">
            {t(
              `Skip it now and it comes back tomorrow. ${wrong === 1 && !failed ? "One wrong try is fine." : ""}`,
              `Если пропустить, она вернётся завтра. ${wrong === 1 && !failed ? "Одна неудачная попытка не считается." : ""}`,
            )}
          </p>
        )}
      </section>
    </div>
  );
}

function Step({ n, active, done, children }: { n: number; active: boolean; done: boolean; children: React.ReactNode }) {
  return (
    <li className={`flex items-center gap-3 ${active ? "font-semibold" : "text-ink/80"}`}>
      <span
        aria-hidden="true"
        className={`flex size-7 shrink-0 items-center justify-center rounded-full border-2 text-sm font-semibold ${
          done ? "border-win text-win" : active ? "border-ink bg-action text-on-action" : "border-ink/20"
        }`}
      >
        {done ? "✓" : n}
      </span>
      {children}
    </li>
  );
}

function Button({ onClick, children, quiet, disabled }: { onClick: () => void; children: React.ReactNode; quiet?: boolean; disabled?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={`rounded-lg px-4 py-2 font-semibold disabled:opacity-50 ${
        quiet ? "border-2 border-ink/20 hover:border-ink" : "bg-action text-on-action hover:bg-action/90"
      }`}
    >
      {children}
    </button>
  );
}
