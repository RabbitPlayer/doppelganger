import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { BrilliantMoves } from "@/components/BrilliantMoves";
import { Mirror } from "@/components/Mirror";
import { ScoreLegend, ScoreList } from "@/components/ScoreBar";
import { ShareCard } from "@/components/ShareCard";
import { SiteHeader } from "@/components/SiteHeader";
import { mainSpeed } from "@/lib/card";
import { decimal, gamesRu, plural, type Translate, withLang, type Words } from "@/lib/i18n";
import { labelName, speedName } from "@/lib/labels";
import { type Count, endingName, fetchReport, type Platform, PLATFORM_NAMES, type Report } from "@/lib/report";
import { getLang, getT } from "@/lib/serverLang";

type Props = PageProps<"/[lang]/report/[platform]/[username]">;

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
  const t = await getT();
  const metadata: Metadata = {
    title: t(`${name}'s Style Report | Doppelganger`, `${name}: отчёт о стиле | Doppelganger`),
    description: t(
      `How ${name} plays on ${site}: openings, results, habits and what to train first.`,
      `Как ${name} играет на ${site}: дебюты, результаты, привычки и что тренировать в первую очередь.`,
    ),
    twitter: { card: "summary_large_image" },
  };
  // A link shared with ?card=blitz previews the card with the blitz rating.
  // Without it, the default card from opengraph-image.tsx is used.
  if (card && isPlatform(platform)) {
    const url = withLang(`/report/${platform}/${username}/card?speed=${card}`, await getLang());
    const image = { url, width: 1200, height: 630 };
    metadata.openGraph = { images: [image] };
    metadata.twitter = { card: "summary_large_image", images: [image] };
  }
  return metadata;
}

export default function ReportPage({ params, searchParams }: Props) {
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-10 sm:py-14">
      <SiteHeader />
      <Suspense fallback={<Loading />}>
        <ReportLoader params={params} searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

async function Loading() {
  const t = await getT();
  return (
    <div className="mt-16 max-w-xl" role="status">
      <p className="heading-3xl">{t("Reading your games…", "Читаем твои партии…")}</p>
      <p className="mt-3 text-muted">
        {t(
          "We're downloading your recent games and counting your habits. Big accounts can take up to a minute. If nobody has visited for a couple of days, the server first needs about half a minute to wake up.",
          "Загружаем твои последние партии и считаем привычки. Если партий много, это займёт до минуты. Если сюда пару дней никто не заходил, серверу сначала нужно около полминуты, чтобы проснуться.",
        )}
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

  const t = await getT();
  const result = await fetchReport(platform, username, await getLang());
  if (!result.ok) {
    return (
      <Problem
        title={result.status === 404 ? t("Player not found", "Игрок не найден") : t("We couldn't build this report", "Не получилось построить отчёт")}
        message={result.message}
        hint={
          result.status === 404
            ? t(
                `Check the spelling, or try ${platform === "lichess" ? "Chess.com" : "Lichess"} instead.`,
                `Проверь, правильно ли написан ник, или попробуй ${platform === "lichess" ? "Chess.com" : "Lichess"}.`,
              )
            : t("Try again in a minute.", "Попробуй ещё раз через минуту.")
        }
      />
    );
  }
  if (result.report.empty) {
    return (
      <Problem
        title={t("No games to read", "Нет партий для отчёта")}
        message={t(
          `${username} has no finished standard chess games on ${PLATFORM_NAMES[platform]}.`,
          `У игрока ${username} нет законченных партий в обычные шахматы на ${PLATFORM_NAMES[platform]}.`,
        )}
        hint={t(
          "Play a few games and come back, or try your other account.",
          "Сыграй несколько партий и возвращайся или попробуй другой аккаунт.",
        )}
      />
    );
  }
  return <StyleReport report={result.report} card={card} />;
}

async function Problem({ title, message, hint }: { title: string; message: string; hint: string }) {
  const t = await getT();
  return (
    <div className="mt-16 max-w-xl">
      <h1 className="heading-3xl">{title}</h1>
      <p className="mt-3 text-lg">{message}</p>
      <p className="mt-1 text-muted">{hint}</p>
      <Link href="/" className="mt-6 inline-block rounded-lg bg-action px-5 py-3 font-semibold text-on-action">
        {t("Try another username", "Попробовать другой ник")}
      </Link>
    </div>
  );
}

// ------------------------------------------------------------------ the report

function Section({ title, note, children }: { title: string; note?: string; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="heading-2xl">{title}</h2>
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

// Plain lines shown under specific numbers, keyed by the row label the backend sends (English in both languages).
const OPPONENT_HINTS: Record<string, Words> = {
  "50+ points higher": ["How you do against people rated at least 50 points above you.", "Твой результат против тех, чей рейтинг выше хотя бы на 50."],
  "Within 50 points": ["How you do against people at about your level.", "Твой результат против соперников примерно твоего уровня."],
  "50+ points lower": ["How you do against people rated at least 50 points below you. You should win most of these.", "Твой результат против тех, чей рейтинг ниже хотя бы на 50. Большинство таких партий стоит выигрывать."],
};
const LENGTH_HINTS: Record<string, Words> = {
  "Up to 30 moves": ["Short games are usually decided by an early trap or a big blunder.", "Короткие партии обычно решает ранняя ловушка или грубый зевок."],
  "31–60 moves": ["Most games end here, in the middlegame or early endgame.", "Здесь заканчивается большинство партий: в миттельшпиле или в начале эндшпиля."],
  "Over 60 moves": ["Long games usually come down to the endgame and the clock.", "В долгих партиях обычно всё решают эндшпиль и время."],
};
const SPEED_HINTS: Record<string, Words> = {
  Bullet: ["The fastest games: about 1 to 2 minutes each.", "Самые быстрые партии: примерно 1–2 минуты на игрока."],
  Blitz: ["Fast games: about 3 to 5 minutes each.", "Быстрые партии: примерно 3–5 минут на игрока."],
  Rapid: ["Slower games: 10 minutes or more each, more time to think.", "Партии помедленнее: от 10 минут на игрока, есть время подумать."],
  Classical: ["Long games: 30 minutes or more each.", "Долгие партии: от 30 минут на игрока."],
  Daily: ["Correspondence: a day or more per move.", "Игра по переписке: день или больше на ход."],
};
const COLOR_HINTS: Record<string, Words> = {
  White: ["Games where you had the white pieces and moved first.", "Партии, где у тебя белые фигуры и первый ход."],
  Black: ["Games where you had the black pieces and moved second.", "Партии, где у тебя чёрные фигуры и ход вторым."],
};
const LOSS_HINTS: Record<string, Words> = {
  time: ["Your clock ran out.", "У тебя закончилось время."],
  resign: ["You gave up the game.", "Ты сдаёшь партию."],
  mate: ["You got checkmated.", "Тебе ставят мат."],
  abandoned: ["You left the game before it finished.", "Ты выходишь из партии до её конца."],
};
const DRAW_HINTS: Record<string, Words> = {
  "draw-agreed": ["You and your opponent agreed to a draw.", "Вы с соперником договорились о ничьей."],
  repetition: ["The same position came up three times, which is a draw.", "Одна и та же позиция повторилась три раза: это ничья."],
  stalemate: ["One side had no legal move but wasn't in check, which is a draw.", "У одной стороны нет ходов, но и шаха нет: это ничья."],
  "insufficient-material": ["Neither side had enough pieces left to checkmate.", "Ни у кого не осталось фигур, чтобы поставить мат."],
  "50-move-rule": ["50 moves each passed with no capture or pawn move.", "50 ходов подряд никто ничего не взял и не пошёл пешкой."],
  "timeout-vs-insufficient": ["A clock ran out, but the other side couldn't have checkmated anyway.", "Время закончилось, но поставить мат сопернику всё равно было нечем."],
};
const WIN_HINTS: Record<string, Words> = {
  time: ["Your opponent's clock ran out.", "У соперника закончилось время."],
  resign: ["Your opponent gave up.", "Соперник сдался."],
  mate: ["You checkmated them.", "Ты ставишь мат."],
  abandoned: ["Your opponent left the game.", "Соперник вышел из партии."],
};

function listRatings(report: Report, t: Translate) {
  const parts = report.ratings.map((r) => `${speedName(r.speed, t).toLowerCase()} ${r.rating}`);
  if (parts.length === 0) return "";
  const text = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} ${t("and", "и")} ${parts.at(-1)}`;
  return text.charAt(0).toUpperCase() + text.slice(1);
}

async function StyleReport({ report, card }: { report: Report; card: string | null }) {
  const t = await getT();
  const { player, sample, results, openings, endings, style, engine } = report;
  const site = PLATFORM_NAMES[player.platform];
  const ratings = listRatings(report, t);
  const reportPath = `/report/${player.platform}/${encodeURIComponent(player.username)}`;
  const initialSpeed = report.ratings.find((r) => r.speed.toLowerCase() === card)?.speed ?? null;

  return (
    <article className="mt-12">
      {/* Hero: the player and their reflection */}
      <header>
        <p className="mb-3 text-muted">{t("Style Report", "Отчёт о стиле")}</p>
        <Mirror text={player.username} maxRem={5.6} />
        <p className="mt-2 max-w-2xl text-lg">
          {ratings ? t(`${ratings} on ${site}. `, `${ratings} на ${site}. `) : t(`On ${site}. `, `На ${site}. `)}
          {t(
            `Based on ${sample.games} games from ${sample.from} to ${sample.to}, where you score `,
            `Это ${gamesRu(sample.games)} с ${sample.from} по ${sample.to}, и твой результат в них `,
          )}
          <strong>{results.overall.score_pct}%</strong>.
        </p>
        <p className="mt-1 max-w-2xl text-sm text-ink/80">
          {t(
            "Your rating goes up when you win and down when you lose, so it shows how strong you are right now. Your score counts a win as 1 point and a draw as half, so 50% means you win as often as you lose.",
            "Рейтинг растёт, когда ты выигрываешь, и падает, когда проигрываешь: он показывает твою силу сейчас. В результате победа считается за 1 очко, а ничья за половину, поэтому 50% значит, что побед и поражений поровну.",
          )}
        </p>
      </header>

      {report.summary?.length > 0 && (
        <section className="mt-12 max-w-2xl border-l-4 border-ink pl-5">
          <h2 className="heading-2xl">{t("Your style in 3 sentences", "Твой стиль в 3 предложениях")}</h2>
          <div className="mt-3 space-y-3 text-lg leading-relaxed">
            {report.summary.map((sentence) => (
              <p key={sentence}>{sentence}</p>
            ))}
          </div>
        </section>
      )}

      {report.train_first.length > 0 && (
        <section className="mt-14">
          <h2 className="heading-2xl">
            {t(
              `Your top ${report.train_first.length === 1 ? "thing" : `${report.train_first.length} things`} to train`,
              report.train_first.length === 1
                ? "Главная тема для тренировки"
                : `${report.train_first.length} главные темы для тренировки`,
            )}
          </h2>
          <p className="mt-1 text-ink/80">
            {t(
              "The biggest leaks in your games, most important first.",
              "Где ты теряешь больше всего очков, начиная с самого важного.",
            )}
          </p>
          <ol className="mt-5 grid gap-6 md:grid-cols-3">
            {report.train_first.map((idea, i) => (
              <li key={idea.title} className="rounded-xl bg-action p-5 text-on-action">
                <span className="font-display text-[1.75rem] leading-tight font-extrabold text-on-action/80" aria-hidden="true">
                  {i + 1}
                </span>
                <h3 className="mt-2 heading-lg">{idea.title}</h3>
                <p className="mt-2 text-sm text-paper/85">{idea.why}</p>
                <p className="mt-3 text-sm text-on-action/80">{idea.tip}</p>
              </li>
            ))}
          </ol>
        </section>
      )}

      <section className="mt-14 flex flex-col gap-5 rounded-2xl border-2 border-ink p-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="max-w-xl">
          <h2 className="heading-2xl">{t("Fix your mistakes", "Работа над ошибками")}</h2>
          <p className="mt-1 text-ink/80">
            {t(
              "Go back to the moments that cost you real games. Find a better move, then prove it against a bot as strong as your opponent was.",
              "Вернись к моментам, которые стоили тебе настоящих партий. Найди ход лучше, а потом докажи это в игре против бота с рейтингом твоего соперника.",
            )}
          </p>
        </div>
        <Link
          href={`/train/${player.platform}/${encodeURIComponent(player.username)}`}
          className="shrink-0 self-start rounded-lg bg-action px-6 py-3 font-semibold text-on-action hover:bg-action/90 sm:self-center"
        >
          {t("Fix your mistakes", "Исправить ошибки")}
        </Link>
      </section>

      <BrilliantMoves platform={player.platform} username={player.username} />

      <section className="mt-14 flex flex-col gap-5 rounded-2xl border-2 border-ink p-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="max-w-xl">
          <h2 className="heading-2xl">{t("Play your twin", "Сыграй с двойником")}</h2>
          <p className="mt-1 text-ink/80">
            {t(
              "A bot that plays your openings, move for move, then plays like a human at your rating. Beat it, then try the +100 and +200 versions of yourself.",
              "Бот, который ход в ход повторяет твои дебюты, а дальше играет как человек с твоим рейтингом. Обыграй его, а потом попробуй версии себя на +100 и +200.",
            )}
          </p>
        </div>
        <Link
          href={`/play/${player.platform}/${encodeURIComponent(player.username)}`}
          className="shrink-0 self-start rounded-lg bg-action px-6 py-3 font-semibold text-on-action hover:bg-action/90 sm:self-center"
        >
          {t("Play your twin", "Сыграть с двойником")}
        </Link>
      </section>

      <ShareCard
        reportPath={reportPath}
        ratings={report.ratings}
        defaultSpeed={mainSpeed(report)}
        initialSpeed={initialSpeed}
        alt={t(
          `Style Report card for ${player.username}: ${style.label}`,
          `Карточка отчёта о стиле, ${player.username}: ${style.label}`,
        )}
      />

      <div className="mt-16 flex flex-wrap items-end justify-between gap-4 border-b-2 border-ink/10 pb-4">
        <h2 className="heading-3xl">{t("The details", "Подробности")}</h2>
        <ScoreLegend />
      </div>
      <p className="mt-4 max-w-2xl text-ink/80">
        <strong className="text-ink">{t("How to read the bars:", "Как читать полоски:")}</strong>{" "}
        {t(
          "the percentage is your score. A win counts as 1 point, a draw as half a point. 50% means you win as often as you lose; above 50% is good.",
          "процент это твой результат. Победа считается за 1 очко, ничья за половину. 50% значит, что побед и поражений поровну, а больше 50% уже хорошо.",
        )}
      </p>

      <div className="mt-10 grid gap-x-16 gap-y-14 md:grid-cols-2">
        <Section title={t("Results", "Результаты")}>
          <SubHeading>{t("By colour", "По цвету фигур")}</SubHeading>
          <ScoreList buckets={results.by_color} hints={COLOR_HINTS} />
          <SubHeading explain={t("How well you do in each speed of game.", "Как у тебя идут партии с разным временем.")}>
            {t("By time control", "По контролю времени")}
          </SubHeading>
          <ScoreList buckets={results.by_speed} hints={SPEED_HINTS} />
        </Section>

        <Section
          title={t("Stronger and weaker opponents", "Сильные и слабые соперники")}
          note={t("Ratings are compared at the start of each game.", "Сравниваем рейтинги перед началом каждой партии.")}
        >
          <ScoreList buckets={report.opponents} empty={t("No rated games yet.", "Рейтинговых партий пока нет.")} hints={OPPONENT_HINTS} />
          <SubHeading explain={t(
              "Counted in your moves plus your opponent's moves, so 30 moves means 30 each.",
              "30 ходов значит 30 твоих и 30 ходов соперника.",
            )}>
            {t("By game length", "По длине партии")}
          </SubHeading>
          <ScoreList buckets={report.length} hints={LENGTH_HINTS} />
        </Section>

        <Section title={t("Openings as White", "Дебюты за белых")}>
          <SubHeading explain={t(
              "The very first move you play with white, and how you score after it.",
              "Самый первый ход белыми и твой результат после него.",
            )}>
            {t("Your first move", "Твой первый ход")}
          </SubHeading>
          <ScoreList buckets={openings.white_first_move} empty={t("Not enough games yet.", "Пока мало партий.")} />
          <SubHeading explain={t(
              "The openings your games turned into most often, and your score in each.",
              "Дебюты, которые чаще всего получаются в твоих партиях, и результат в каждом.",
            )}>
            {t("Most played openings", "Самые частые дебюты")}
          </SubHeading>
          <ScoreList buckets={openings.as_white} empty={t("Not enough games yet.", "Пока мало партий.")} />
        </Section>

        <Section title={t("Openings as Black", "Дебюты за чёрных")}>
          <SubHeading explain={t(
              "Your usual reply when White starts by moving the king's pawn two squares.",
              "Как ты обычно отвечаешь, когда белые начинают королевской пешкой на два поля.",
            )}>
            {t("Against 1.e4", "Против 1.e4")}
          </SubHeading>
          <ScoreList buckets={openings.black_vs_e4} empty={t("Not enough games yet.", "Пока мало партий.")} />
          <SubHeading explain={t(
              "Your usual reply when White starts by moving the queen's pawn two squares.",
              "Как ты обычно отвечаешь, когда белые начинают ферзевой пешкой на два поля.",
            )}>
            {t("Against 1.d4", "Против 1.d4")}
          </SubHeading>
          <ScoreList buckets={openings.black_vs_d4} empty={t("Not enough games yet.", "Пока мало партий.")} />
          <SubHeading explain={t(
              "The openings your games turned into most often, and your score in each.",
              "Дебюты, которые чаще всего получаются в твоих партиях, и результат в каждом.",
            )}>
            {t("Most played openings", "Самые частые дебюты")}
          </SubHeading>
          <ScoreList buckets={openings.as_black} empty={t("Not enough games yet.", "Пока мало партий.")} />
        </Section>

        <Section
          title={t("How your games end", "Как заканчиваются твои партии")}
          note={t(
            "The percentages show what share of those games ended each way.",
            "Проценты показывают, какая доля этих партий закончилась именно так.",
          )}
        >
          <Endings title={t("When you lose", "Поражения")} counts={endings.losses} total={endings.total_losses} hints={LOSS_HINTS} />
          <Endings title={t("When you win", "Победы")} counts={endings.wins} total={results.overall.wins} hints={WIN_HINTS} />
          {results.overall.draws > 0 && (
            <Endings title={t("When you draw", "Ничьи")} counts={endings.draws} total={results.overall.draws} hints={DRAW_HINTS} />
          )}
        </Section>

        <Section title={t("Habits", "Привычки")} note={t("Counted from your own moves only.", "Считаем только твои ходы.")}>
          <dl className="divide-y divide-ink/10">
            <Habit
              label={t("Castles", "Рокировка")}
              value={t(`${style.castled_pct}% of games`, `${style.castled_pct}% партий`)}
              detail={
                t(
                  "How often you castle, the move that tucks your king away safely.",
                  "Как часто ты делаешь рокировку: этот ход прячет короля в безопасное место.",
                ) +
                (style.avg_castle_move
                  ? t(
                      ` You usually do it around move ${style.avg_castle_move}, on the kingside ${style.kingside_pct}% of the time.`,
                      ` Обычно около ${style.avg_castle_move}-го хода, в ${style.kingside_pct}% случаев короткую.`,
                    )
                  : "")
              }
            />
            <Habit
              label={t("Early queen moves", "Ранние ходы ферзём")}
              value={t(
                `${style.early_queen_moves_per_game} per game`,
                `${decimal(style.early_queen_moves_per_game, t)} за партию`,
              )}
              detail={t(
                "How often you move your queen in your first 10 moves. Bringing it out early can get it chased around.",
                "Сколько раз ты ходишь ферзём за первые 10 ходов. Если вывести его рано, за ним начнут гоняться.",
              )}
            />
            <Habit
              label={t("Captures", "Взятия")}
              value={t(`${style.capture_pct}% of moves`, `${decimal(style.capture_pct, t)}% ходов`)}
              detail={t(
                "How often your move takes one of your opponent's pieces. Around 20–25% is normal.",
                "Как часто ты своим ходом что-то берёшь у соперника. Обычно это 20–25%.",
              )}
            />
            <Habit
              label={t("Checks", "Шахи")}
              value={t(`${style.check_pct}% of moves`, `${decimal(style.check_pct, t)}% ходов`)}
              detail={t(
                "How often your move attacks the enemy king. Higher means a more attacking style.",
                "Как часто твой ход нападает на короля соперника. Чем больше, тем атакующее стиль.",
              )}
            />
          </dl>
        </Section>

        {engine && (
          <Section
            title={t("Engine check", "Проверка компьютером")}
            note={t(
              `A chess computer checked ${engine.games} of your games on ${site}. Ask ${site} to analyze more games for sharper numbers.`,
              `Шахматный компьютер на ${site} проверил ${engine.games} ${plural(engine.games, "твою партию", "твои партии", "твоих партий")}. Запусти на ${site} анализ других партий, и цифры станут точнее.`,
            )}
          >
            <dl className="grid grid-cols-1 gap-x-6 gap-y-5 sm:grid-cols-2">
              <Stat
                label={t("Accuracy", "Точность")}
                value={engine.accuracy !== null ? `${decimal(engine.accuracy, t)}%` : null}
                explain={t(
                  "How close your moves were to the computer's best moves. 100% would be perfect.",
                  "Насколько твои ходы близки к лучшим ходам компьютера. 100% это идеальная игра.",
                )}
              />
              <Stat
                label={t("Average centipawn loss", "Средняя потеря в сантипешках")}
                value={engine.acpl !== null ? decimal(engine.acpl, t) : null}
                explain={t(
                  "How much you give away per move compared with the best move, in hundredths of a pawn. Lower is better.",
                  "Сколько ты в среднем теряешь за ход по сравнению с лучшим ходом, в сотых долях пешки. Чем меньше, тем лучше.",
                )}
              />
              <Stat
                label={t("Blunders per game", "Зевки за партию")}
                value={engine.blunders_per_game !== null ? decimal(engine.blunders_per_game, t) : null}
                explain={t(
                  "A blunder is a bad move that throws away a lot, like losing a piece or the game.",
                  "Зевок это грубая ошибка, которая стоит очень дорого: фигуры или всей партии.",
                )}
              />
              <Stat
                label={t("Mistakes per game", "Ошибки за партию")}
                value={engine.mistakes_per_game !== null ? decimal(engine.mistakes_per_game, t) : null}
                explain={t(
                  "A mistake is smaller than a blunder but still costs you real chances.",
                  "Ошибка меньше зевка, но тоже заметно снижает шансы.",
                )}
              />
              <Stat
                label={t("Inaccuracies per game", "Неточности за партию")}
                value={engine.inaccuracies_per_game !== null ? decimal(engine.inaccuracies_per_game, t) : null}
                explain={t(
                  "An inaccuracy is a slightly weaker move than the best one.",
                  "Неточность это ход чуть слабее лучшего.",
                )}
              />
            </dl>
            {engine.phases.length > 0 && <BlunderPhases phases={engine.phases} />}
          </Section>
        )}
      </div>

      <footer className="mt-20 flex flex-wrap items-center justify-between gap-4 border-t-2 border-ink/10 pt-6 text-sm text-muted">
        <p>
          {t("Games from", "Партии с")} {site}
          {player.profile_url && (
            <>
              {" "}
              (
              <a href={player.profile_url} className="underline" target="_blank" rel="noreferrer">
                {t("profile", "профиль")}
              </a>
              )
            </>
          )}
          {t(". Updated at most once an hour.", ". Обновляем не чаще раза в час.")}
        </p>
        <Link href="/" className="font-semibold text-ink underline">
          {t("Look up another player", "Посмотреть другого игрока")}
        </Link>
      </footer>
    </article>
  );
}

async function Endings({
  title,
  counts,
  total,
  hints = {},
}: {
  title: string;
  counts: Count[];
  total: number;
  hints?: Record<string, Words>;
}) {
  const t = await getT();
  if (total === 0) return null;
  return (
    <div className="mt-6 first:mt-0">
      <h3 className="text-sm font-semibold text-muted">
        {title} ({t(`${total} ${total === 1 ? "game" : "games"}`, gamesRu(total))})
      </h3>
      <ul className="mt-2 space-y-2">
        {counts.map((c) => (
          <li key={c.label} className="grid grid-cols-[minmax(0,9rem)_1fr_3.5rem] items-center gap-x-3">
            <span className="text-sm leading-tight">{endingName(c.label, t)}</span>
            <span className="h-2 rounded-[4px] bg-ink/70" style={{ width: `${c.pct ?? 0}%` }} aria-hidden="true" />
            <span className="text-right text-sm font-semibold">{c.pct}%</span>
            {hints[c.label] && <span className="col-span-3 text-sm text-ink/80">{t(...hints[c.label])}</span>}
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
        <dd className="heading-xl">{value}</dd>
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
      <dd className="heading-3xl">{value}</dd>
      <dd className="text-sm text-ink/80">{explain}</dd>
    </div>
  );
}

async function BlunderPhases({ phases }: { phases: NonNullable<Report["engine"]>["phases"] }) {
  const t = await getT();
  const max = Math.max(...phases.map((p) => p.blunder_rate_pct ?? 0), 1);
  return (
    <div className="mt-8">
      <h3 className="text-sm font-semibold text-muted">{t("Share of your moves that are blunders", "Какая доля твоих ходов зевки")}</h3>
      <p className="text-sm text-ink/80">
        {t(
          "Which part of the game your blunders happen in. The longest bar is where to be most careful.",
          "В какой части партии ты чаще зеваешь. Где полоска длиннее, там нужно быть внимательнее всего.",
        )}
      </p>
      <ul className="mt-2 space-y-2">
        {phases.map((p) => (
          <li key={p.label} className="grid grid-cols-[minmax(0,9rem)_1fr_3.5rem] items-center gap-3">
            <span className="text-sm">{labelName(p.label, t)}</span>
            <span
              className="h-3 rounded-r-[4px] bg-loss"
              style={{ width: `${((p.blunder_rate_pct ?? 0) / max) * 100}%` }}
              title={t(`${p.blunders} blunders in ${p.moves} moves`, `Зевков: ${p.blunders}, ходов: ${p.moves}`)}
              aria-hidden="true"
            />
            <span className="text-right heading-lg tabular-nums">{p.blunder_rate_pct === null ? "–" : decimal(p.blunder_rate_pct, t)}%</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
