"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { type Lang, plural, type Translate, withLang } from "@/lib/i18n";
import { type Platform, PLATFORM_NAMES } from "@/lib/report";
import { wakeSounds } from "@/lib/sounds";
import {
  addDays, dayOf, dueCount, forget, HOLD_MOVES, loadStore, type Mistake, record, saveStore, type Scan, session, type Store,
} from "@/lib/training";

import { useLang, useT } from "../Language";
import { MistakeTrainer } from "./MistakeTrainer";

const POLL_MS = 3000;

type Result = { mistake: Mistake; fixed: boolean };

// Outside the component: only used when something happens, never while drawing.
function today(): string {
  return dayOf(new Date());
}

/** "tomorrow", "in 3 days", or null when it doesn't come back. */
function whenBack(store: Store, id: string, day: string, t: Translate): string | null {
  const due = store[id]?.due;
  if (!due) return null;
  if (due <= addDays(day, 1)) return t("tomorrow", "завтра");
  let days = 1;
  while (addDays(day, days) < due) days++;
  return t(`in ${days} days`, `через ${days} ${plural(days, "день", "дня", "дней")}`);
}

/** The kind of mistake you make most, in words, if one stands out. */
function pattern(mistakes: Mistake[], t: Translate): string | null {
  const groups: [string[], (n: number) => string][] = [
    [["hanging", "hanging_moved"], (n) => t(`In ${n} of them, you left a piece where it could be taken.`, `В ${n} из них фигура осталась под боем.`)],
    [["fork"], (n) => t(`In ${n} of them, you allowed a fork: one piece attacking two.`, `В ${n} из них у соперника появилась вилка: одна фигура нападает сразу на две.`)],
    [["allows_mate"], (n) => t(`In ${n} of them, you let your opponent checkmate you.`, `В ${n} из них соперник получил возможность поставить мат.`)],
    [["missed_mate", "missed_win"], (n) => t(`In ${n} of them, you missed a chance to win a piece or give checkmate.`, `В ${n} из них был шанс выиграть фигуру или поставить мат.`)],
  ];
  const counted = groups
    .map(([kinds, say]) => ({ n: mistakes.filter((m) => kinds.includes(m.kind)).length, say }))
    .sort((a, b) => b.n - a.n)[0];
  return counted.n >= 2 ? counted.say(counted.n) : null;
}

function mistakesRu(n: number): string {
  return `${n} ${plural(n, "ошибка", "ошибки", "ошибок")}`;
}

/** Fix your mistakes: the overview, a session of up to 5, and how it went. */
export function Training({ platform, username }: { platform: Platform; username: string }) {
  const lang = useLang();
  const t = useT();
  const [scan, setScan] = useState<Scan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [round, setRound] = useState(0); // asking again after a problem
  const [day, setDay] = useState("");
  const [store, setStore] = useState<Store>({});
  const [remembers, setRemembers] = useState(true); // false: this browser won't save
  const [queue, setQueue] = useState<Mistake[]>([]);
  const [index, setIndex] = useState(0);
  const [results, setResults] = useState<Result[]>([]);
  const [skipped, setSkipped] = useState<ReadonlySet<string>>(new Set());
  const loaded = useRef(false); // what this browser remembers is read once, with the first answer

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function ask() {
      const answer = await fetchScan(platform, username, lang);
      if (stopped) return;
      if (!loaded.current) {
        loaded.current = true;
        setStore(loadStore(platform, username));
      }
      setDay(today());
      if (typeof answer === "string") {
        setError(answer);
        return;
      }
      setError(null);
      setScan(answer);
      if (answer.status === "scanning") timer = setTimeout(() => void ask(), POLL_MS);
    }
    void ask();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [platform, username, lang, round]);

  function save(next: Store) {
    setStore(next);
    setRemembers(saveStore(platform, username, next));
  }
  function start() {
    wakeSounds();
    const now = today();
    setDay(now);
    setQueue(session(store, scan?.mistakes ?? [], now, skipped));
    setIndex(0);
    setResults([]);
    window.scrollTo({ top: 0 }); // the board starts at the top (phones)
  }
  function finished(mistake: Mistake, fixed: boolean) {
    const now = today();
    setDay(now);
    save(record(store, mistake, fixed, now));
    setResults((prev) => [...prev, { mistake, fixed }]);
  }
  function next() {
    setIndex((i) => i + 1);
    window.scrollTo({ top: 0 }); // you asked for the next one: back up to the board (phones)
  }
  function skip(mistake: Mistake, tried: boolean) {
    if (tried) finished(mistake, false); // it wasn't solved, so it comes back tomorrow
    else setSkipped((prev) => new Set([...prev, mistake.id]));
    next();
  }
  function gone(mistake: Mistake) {
    save(forget(store, mistake.id)); // its stamp no longer fits
    setSkipped((prev) => new Set([...prev, mistake.id]));
  }

  const title = <h1 className="mt-8 heading-3xl">{t("Fix your mistakes", "Работа над ошибками")}</h1>;
  const current = queue[index];
  if (current) {
    return (
      <>
        {title}
        <MistakeTrainer
          key={current.id}
          platform={platform}
          username={username}
          mistake={current}
          number={index + 1}
          total={queue.length}
          back={whenBack(store, current.id, day, t)}
          onFinished={(fixed) => finished(current, fixed)}
          onNext={next}
          onSkip={(tried) => skip(current, tried)}
          onGone={() => gone(current)}
        />
      </>
    );
  }

  const mistakes = scan?.mistakes ?? [];
  const ready = scan ? session(store, mistakes, day, skipped) : [];
  const again = scan ? dueCount(store, day) : 0;
  const scanning = scan?.status === "scanning";
  const fixedCount = results.filter((r) => r.fixed).length;
  const common = pattern(mistakes, t);

  return (
    <>
      {title}
      {queue.length > 0 ? (
        <section id="session-end" className="mt-6 max-w-2xl">
          <h2 className="heading-2xl">
            {results.length === 0
              ? t("Nothing trained this time", "В этот раз без тренировки")
              : t(`You fixed ${fixedCount} of ${results.length}`, `Исправлено: ${fixedCount} из ${results.length}`)}
          </h2>
          {results.length > 0 && (
            <>
              <p className="mt-1 text-ink/80">
                {t(
                  "Fixed means you found a better move yourself and kept the position at the first go. Mistakes come back later to check that the fix has stuck.",
                  "«Исправлено» значит, что ход лучше найден без подсказки и позиция удержана с первого раза. Ошибки возвращаются позже, чтобы проверить, что всё запомнилось.",
                )}
              </p>
              <ul className="mt-4 space-y-2">
                {results.map(({ mistake, fixed }) => {
                  const back = whenBack(store, mistake.id, day, t);
                  return (
                    <li key={mistake.id} className="flex flex-wrap justify-between gap-x-4 rounded-lg bg-card px-4 py-3">
                      <span>
                        {t(`Move ${mistake.move_number}`, `Ход ${mistake.move_number}`)}, <strong>{mistake.san}</strong>
                      </span>
                      <span className={fixed ? "font-semibold text-win" : "font-semibold"}>
                        {fixed ? t("Fixed", "Исправлено") : t("Not yet", "Пока нет")}
                        {back
                          ? t(`, back ${back}`, `, вернётся ${back}`)
                          : t(", done for good", ", больше не вернётся")}
                      </span>
                    </li>
                  );
                })}
              </ul>
            </>
          )}
        </section>
      ) : (
        <p className="mt-2 max-w-2xl text-lg">
          {t(
            `These are the moments that cost you the most in your real games on ${PLATFORM_NAMES[platform]}. Find a better move, then keep the position for ${HOLD_MOVES} moves against a bot as strong as your opponent was.`,
            `Это моменты, которые дороже всего стоили тебе в настоящих партиях на ${PLATFORM_NAMES[platform]}. Найди ход лучше, а потом удержи позицию ${HOLD_MOVES} ходов против бота с рейтингом твоего соперника.`,
          )}
        </p>
      )}

      <div className="mt-6 max-w-2xl space-y-4" aria-live="polite">
        {!scan && !error && <p className="heading-xl">{t("Reading your games…", "Читаем твои партии…")}</p>}

        {scan && scan.status !== "no_engine" && queue.length === 0 && scan.games_total > 0 && (
          <p id="scan-summary">
            <strong>
              {t(
                `${mistakes.length} ${mistakes.length === 1 ? "mistake" : "mistakes"} to train from your ${scan.games_done === 1 ? "newest game" : `newest ${scan.games_done} games`}.`,
                `Для тренировки: ${mistakesRu(mistakes.length)}. Проверено партий: ${scan.games_done}.`,
              )}
            </strong>{" "}
            {common}
          </p>
        )}
        {scanning && (
          <div role="status">
            <p className="text-muted">
              {t(
                `Checking your newest games: ${scan.games_done} of ${scan.games_total}. This can take a few minutes the first time. You can start as soon as the first mistakes appear.`,
                `Проверяем новые партии: ${scan.games_done} из ${scan.games_total}. В первый раз это может занять несколько минут. Начинать можно, как только появятся первые ошибки.`,
              )}
            </p>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-square">
              <div className="h-full rounded-full bg-ink" style={{ width: `${(100 * scan.games_done) / Math.max(1, scan.games_total)}%` }} />
            </div>
          </div>
        )}

        {ready.length > 0 && (
          <div>
            <button
              id="start-training"
              type="button"
              onClick={start}
              className="rounded-lg bg-action px-6 py-3 font-semibold text-on-action hover:bg-action/90"
            >
              {queue.length > 0
                ? t(`Train ${ready.length} more`, `Ещё ${mistakesRu(ready.length)}`)
                : t(`Start: ${ready.length} ${ready.length === 1 ? "mistake" : "mistakes"}`, `Начать: ${mistakesRu(ready.length)}`)}
            </button>
            {again > 0 && (
              <p className="mt-2 text-sm text-ink/80">
                {t(
                  `${again} from earlier ${again === 1 ? "is" : "are"} back today, to check that the fix has stuck.`,
                  `Сегодня на проверку возвращается: ${mistakesRu(again)}.`,
                )}
              </p>
            )}
          </div>
        )}
        {scan?.status === "done" && ready.length === 0 && (
          <p id="nothing-to-train" className="text-lg">{nothingLeft(scan, store, day, t)}</p>
        )}

        {scan?.status === "no_engine" && (
          <p>{t("Training needs the chess engine on the server, and it isn't installed.", "Для тренировки на сервере нужен шахматный движок, а он не установлен.")}</p>
        )}
        {(error || scan?.status === "failed") && (
          <div className="rounded-lg border-2 border-loss/40 bg-loss/5 p-3">
            <p>
              {error ??
                t(
                  "Checking your games stopped halfway. The games checked so far are saved.",
                  "Проверка партий остановилась на середине. Уже проверенные партии сохранены.",
                )}
            </p>
            <button type="button" onClick={() => setRound((n) => n + 1)} className="mt-2 font-semibold underline">
              {t("Try again", "Попробовать ещё раз")}
            </button>
          </div>
        )}

        <p className="text-sm text-muted">
          {remembers
            ? t(
                "Your training is saved in this browser. On another device, or after clearing the browser's data, it starts fresh.",
                "Тренировка сохраняется в этом браузере. На другом устройстве или после очистки данных браузера она начнётся заново.",
              )
            : t(
                "This browser doesn't allow saving, so your training is lost when you close the page.",
                "Этот браузер не разрешает сохранять данные, поэтому тренировка пропадёт, когда ты закроешь страницу.",
              )}
        </p>
        <p className="flex flex-wrap gap-x-5 gap-y-1">
          <Link href={`/play/${platform}/${encodeURIComponent(username)}`} className="font-semibold underline">
            {t("Play your twin", "Сыграть с двойником")}
          </Link>
          <Link href={`/report/${platform}/${encodeURIComponent(username)}`} className="font-semibold underline">
            {t("See your Style Report", "Открыть отчёт о стиле")}
          </Link>
        </p>
      </div>
    </>
  );
}

function nothingLeft(scan: Scan, store: Store, day: string, t: Translate): string {
  if (scan.games_total === 0) {
    return t(
      "There are no games to check yet. We need finished games with at least 10 moves by each side.",
      "Пока нет партий для проверки. Нужны законченные партии, где каждая сторона сделала хотя бы 10 ходов.",
    );
  }
  const waiting = Object.values(store).filter((s) => s.due !== null && s.due > day);
  if (waiting.length === 0) {
    return scan.mistakes.length === 0
      ? t("No big mistakes in your newest games. Well played!", "В последних партиях нет больших ошибок. Отлично!")
      : t("That's everything for now. Play a few games and come back.", "Пока это всё. Сыграй несколько партий и возвращайся.");
  }
  const soonest = waiting.sort((a, b) => (a.due as string).localeCompare(b.due as string))[0];
  const back = whenBack(store, soonest.mistake.id, day, t);
  return t(`All done for today. The next check is ${back}.`, `На сегодня всё. Следующая проверка ${back}.`);
}

/** The scan so far, or what went wrong in words. */
async function fetchScan(platform: Platform, username: string, lang: Lang): Promise<Scan | string> {
  const problem = lang === "ru" ? "Не получилось прочитать твои партии. Попробуй ещё раз через минуту." : "We couldn't read your games. Try again in a minute.";
  try {
    const response = await fetch(withLang(`/api/train/${platform}/${encodeURIComponent(username)}`, lang));
    const data = await response.json();
    return response.ok ? (data as Scan) : (data.detail ?? problem);
  } catch {
    return problem;
  }
}
