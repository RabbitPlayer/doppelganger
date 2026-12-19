"use client";

import { Chess, DEFAULT_POSITION, type Square } from "chess.js";
import { useEffect, useMemo, useRef, useState } from "react";

import { type GameEnd, gameEnd, resigned } from "@/lib/gameEnd";
import { gameInProgress } from "@/lib/gameInProgress";
import { gamesRu, plural, withLang } from "@/lib/i18n";
import { levelName, speedName } from "@/lib/labels";
import { type RatingLabel, RATINGS } from "@/lib/ratings";
import { moveSound, playSound, ratingSound, wakeSounds } from "@/lib/sounds";
import type { LevelKey, TwinInfo, TwinMove } from "@/lib/twin";

import { useLang, useT } from "../Language";
import { SoundButton } from "../SoundButton";
import { GameReview } from "./GameReview";
import { MoveList, type PlayedMove } from "./MoveList";
import { MoveMatch } from "./MoveMatch";
import { PlayBoard } from "./PlayBoard";
import { RatingMark } from "./RatingMark";
import { SourceBadge } from "./SourceBadge";
import { useMoveRatings } from "./useMoveRatings";

type Side = "w" | "b";
type ColorChoice = "white" | "black" | "random";
type Running = { speed: string; level: LevelKey; you: Side };

const TWIN_PAUSE_MS = 450; // the twin answers in ~20 ms; a short pause feels more like a person

// Helpers outside the component: they're only used when you click or move, never while drawing.
function wait(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
function millisecondsSince(start: number) {
  return performance.now() - start;
}
function now() {
  return performance.now();
}
function pickSide(choice: ColorChoice): Side {
  if (choice === "random") return Math.random() < 0.5 ? "w" : "b";
  return choice === "white" ? "w" : "b";
}
/** The sound of a move, and the win sound right after the move that beats the twin. */
function soundOf(san: string, end: GameEnd | null) {
  const won = end?.winner === "you";
  playSound(moveSound(won ? san.replace("#", "") : san)); // mate: the win sound takes the place of the check notes
  if (won) playSound("win", 0.15);
}
function scrollToTop(element: HTMLElement | null) {
  if (!element) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  window.scrollTo({ top: element.getBoundingClientRect().top + window.scrollY - 12, behavior: reduce ? "auto" : "smooth" });
}

export function TwinGame({ info }: { info: TwinInfo }) {
  const { platform, username } = info.player;
  const lang = useLang();
  const t = useT();

  // Settings for the next game.
  const [speed, setSpeed] = useState(info.default_speed);
  const [colorChoice, setColorChoice] = useState<ColorChoice>("white");
  const [level, setLevel] = useState<LevelKey>("twin");

  // The game in progress. The Chess object keeps the full history (needed for draw by repetition).
  const chessRef = useRef(new Chess());
  const gameId = useRef(0);
  const [running, setRunning] = useState<Running | null>(null);
  const [fen, setFen] = useState(DEFAULT_POSITION);
  const [moves, setMoves] = useState<PlayedMove[]>([]);
  const [token, setToken] = useState<string | null>(null); // the server's stamp from the twin's last move
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [end, setEnd] = useState<GameEnd | null>(null);
  const [round, setRound] = useState(0); // a new number for every game (and every "play on"): resets the review
  const [fromPly, setFromPly] = useState(0); // after "play on": where the new part of the game starts
  const [resignAsk, setResignAsk] = useState(false); // Resign needs a second tap
  const resignTimer = useRef<ReturnType<typeof setTimeout> | null>(null); // only the newest ask may time out
  const [showRatings, setShowRatings] = useState(false); // live move ratings: off unless you ask for them
  const chimed = useRef(new Set<string>()); // moves that already had their chime
  const boardBox = useRef<HTMLDivElement>(null);

  const speedInfo = info.speeds.find((s) => s.speed === speed) ?? info.speeds[0];
  const levelInfo = speedInfo.levels.find((l) => l.key === level) ?? speedInfo.levels[0];
  const mistakeEvery = Math.round(1 / (levelInfo.beginner_chance || 1)); // a move on purpose weaker, 1 in this many
  const view = useMemo(() => new Chess(fen), [fen]); // for drawing only
  const you = running?.you ?? "w";
  const yourTurn = running !== null && end === null && !thinking && view.turn() === you;

  // The RU / EN switch asks before it ends a game.
  useEffect(() => {
    gameInProgress.current = moves.length > 0 && end === null;
    return () => {
      gameInProgress.current = false;
    };
  }, [moves.length, end]);

  async function askTwin(id: number, game: Running, lastToken: string | null) {
    setThinking(true);
    setError(null);
    const started = now();
    const noMove = t("The twin couldn't choose a move.", "Двойник не смог выбрать ход.");
    try {
      const history = chessRef.current.history({ verbose: true }).map((m) => m.lan);
      const response = await fetch(withLang(`/api/twin/${platform}/${encodeURIComponent(username)}/move`, lang), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ speed: game.speed, level: game.level, moves: history, token: lastToken }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? noMove);
      await wait(Math.max(0, TWIN_PAUSE_MS - millisecondsSince(started)));
      if (id !== gameId.current) return; // a new game was started meanwhile
      const twin = data as TwinMove;
      const move = chessRef.current.move({
        from: twin.uci.slice(0, 2),
        to: twin.uci.slice(2, 4),
        promotion: twin.uci.slice(4) || undefined,
      });
      setMoves((prev) => [...prev, { san: move.san, uci: move.lan, by: "twin", source: twin.source, detail: twin.detail }]);
      setToken(twin.token);
      setFen(chessRef.current.fen());
      const over = gameEnd(chessRef.current, game.you, t);
      setEnd(over);
      soundOf(move.san, over);
    } catch (err) {
      if (id === gameId.current) setError(err instanceof Error ? err.message : noMove);
    } finally {
      if (id === gameId.current) setThinking(false);
    }
  }

  function newGame() {
    wakeSounds();
    gameId.current += 1;
    chessRef.current = new Chess();
    const side = pickSide(colorChoice);
    const game = { speed, level, you: side };
    setRunning(game);
    setFen(chessRef.current.fen());
    setMoves([]);
    setToken(null);
    setEnd(null);
    setError(null);
    setThinking(false);
    setFromPly(0);
    setResignAsk(false);
    setRound((n) => n + 1);
    if (side === "b") void askTwin(gameId.current, game, null);
  }

  function resign() {
    if (resignTimer.current) clearTimeout(resignTimer.current); // an older ask's timer must not cancel this one
    if (!resignAsk) {
      setResignAsk(true);
      resignTimer.current = setTimeout(() => setResignAsk(false), 3000);
      return;
    }
    gameId.current += 1; // ignore a twin move that's still on its way
    setThinking(false);
    setResignAsk(false);
    setEnd(resigned(t));
  }

  /** "Play on from here" in the review: the game again up to a moment, you to move, same settings. */
  function playOn(ply: number, playOnToken: string) {
    if (!running) return;
    gameId.current += 1;
    const chess = new Chess();
    const prefix = moves.slice(0, ply);
    for (const m of prefix) {
      chess.move({ from: m.uci.slice(0, 2), to: m.uci.slice(2, 4), promotion: m.uci.slice(4) || undefined });
    }
    chessRef.current = chess;
    setFen(chess.fen());
    setMoves(prefix);
    setToken(playOnToken);
    setEnd(null);
    setError(null);
    setThinking(false);
    setFromPly(ply);
    setResignAsk(false);
    setRound((n) => n + 1);
    scrollToTop(boardBox.current); // the one time the page moves on its own: you asked to go back to the board
  }

  // The board only calls this for a legal, complete move (it asks about promotions itself).
  function play(from: Square, to: Square, promotionPiece?: string) {
    if (!running || !yourTurn) return;
    const chess = chessRef.current;
    const move = chess.move({ from, to, promotion: promotionPiece });
    setMoves((prev) => [...prev, { san: move.san, uci: move.lan, by: "you" }]);
    setFen(chess.fen());
    const over = gameEnd(chess, running.you, t);
    setEnd(over);
    soundOf(move.san, over);
    if (!over) void askTwin(gameId.current, running, token);
  }

  const { labels, unavailable: noRatings } = useMoveRatings(showRatings, {
    platform,
    username,
    speed: running?.speed ?? speed,
    moves: moves.map((m) => m.uci),
    token,
  });
  // Your newest move turned out brilliant or great: a chime, once. (After the game, the review's cards do it.)
  const yourPly = moves.findLastIndex((m) => m.by === "you");
  const yourRating = yourPly >= fromPly && !end ? labels[yourPly] : null;
  useEffect(() => {
    const chime = yourRating && ratingSound(yourRating);
    const key = `${round}:${yourPly}`;
    if (!chime || chimed.current.has(key)) return;
    chimed.current.add(key);
    playSound(chime);
  }, [yourRating, yourPly, round]);

  // On the board: the last two moves, yours and the twin's (only the newer one if they went to the same square).
  const onBoard = new Map<string, RatingLabel>();
  for (let ply = Math.max(0, moves.length - 2); ply < moves.length; ply++) {
    const square = moves[ply].uci.slice(2, 4);
    const label = labels[ply];
    if (label) onBoard.set(square, label);
    else onBoard.delete(square);
  }

  const lastTwinMove = [...moves].reverse().find((m) => m.by === "twin");
  const status = !running
    ? t("Press Start game, or change the settings first.", "Нажми «Начать партию» или сначала измени настройки.")
    : end
      ? end.title
      : thinking
        ? t("Your twin is thinking…", "Двойник думает…")
        : view.inCheck()
          ? t("Check! Your move.", "Шах! Твой ход.")
          : fromPly > 0 && moves.length === fromPly
            ? t(
                `Playing on from move ${Math.floor(fromPly / 2) + 1}. Your move.`,
                `Играем дальше с ${Math.floor(fromPly / 2) + 1}-го хода. Твой ход.`,
              )
            : t("Your move.", "Твой ход.");

  return (
    <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,560px)_minmax(0,1fr)]">
      {/* Board */}
      <div className="min-w-0">
        <div ref={boardBox} className="w-full max-w-[560px]">
          <PlayBoard
            id="twin-board"
            fen={fen}
            orientation={you === "w" ? "white" : "black"}
            you={you}
            canMove={yourTurn}
            onMove={play}
            lastMove={moves.at(-1)?.uci}
            ratings={[...onBoard].map(([square, label]) => ({ square, label }))}
          />
        </div>

        <div className="mt-4 max-w-[560px] space-y-2" aria-live="polite">
          <div className="flex items-start justify-between gap-3">
            <p className={end ? "heading-2xl" : "heading-xl"}>{status}</p>
            <SoundButton />
          </div>
          {end && <p className="text-ink/80">{end.detail}</p>}
          {(!running || end) && (
            <button
              type="button"
              onClick={newGame}
              className="rounded-lg bg-action px-6 py-3 font-semibold text-on-action hover:bg-action/90 lg:hidden"
            >
              {running ? t("New game", "Новая партия") : t("Start game", "Начать партию")}
            </button>
          )}
          {running && !end && (
            <button
              type="button"
              onClick={resign}
              aria-pressed={resignAsk}
              className={`rounded-lg border-2 px-3 py-1.5 text-sm font-semibold ${
                resignAsk ? "border-loss bg-loss text-paper" : "border-ink/20 hover:border-ink"
              }`}
            >
              {resignAsk ? t("Tap again to resign", "Нажми ещё раз, чтобы сдаться") : t("Resign", "Сдаться")}
            </button>
          )}
          {lastTwinMove?.source && !end && (
            <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-ink/80">
              <span>
                {t("Your twin played", "Ход двойника:")} <strong className="text-ink">{lastTwinMove.san}</strong>
              </span>
              <SourceBadge source={lastTwinMove.source} />
              <span>{lastTwinMove.detail}</span>
            </p>
          )}
          {error && (
            <div className="rounded-lg border-2 border-loss/40 bg-loss/5 p-3 text-sm">
              <p>{error}</p>
              {running && (
                <button
                  type="button"
                  onClick={() => void askTwin(gameId.current, running, token)}
                  className="mt-2 font-semibold underline"
                >
                  {t("Try again", "Попробовать ещё раз")}
                </button>
              )}
            </div>
          )}
        </div>

        <RatingsSwitch on={showRatings} onChange={setShowRatings} unavailable={noRatings} />

        {running && end && (
          <div className="max-w-[560px]">
            <GameReview
              key={round}
              platform={platform}
              username={username}
              speed={running.speed}
              you={running.you}
              game={moves.map((m) => m.uci).join(" ")}
              fromPly={fromPly}
              token={token}
              onPlayOn={playOn}
            />
          </div>
        )}

        <div className="mt-6 max-w-[560px]">
          <MoveMatch platform={platform} username={username} initial={info.quality} />
        </div>
      </div>

      {/* Settings and moves */}
      <div className="min-w-0 space-y-7">
        <section>
          <h2 className="heading-xl">{t("Time control", "Контроль времени")}</h2>
          <p className="text-sm text-ink/80">
            {t(
              "There's no clock. This picks which of your games and which rating your twin copies.",
              "Часов здесь нет. Это выбор, какие твои партии и какой рейтинг копирует двойник.",
            )}
          </p>
          <Choices
            value={speed}
            onChange={setSpeed}
            options={info.speeds.map((s) => ({ value: s.speed, label: `${speedName(s.speed, t)} ${s.rating}` }))}
          />
          {speedInfo.book_uses_all_games && (
            <p className="mt-2 text-sm text-ink/80">
              {t(
                `You have only ${speedInfo.games} ${speedInfo.label.toLowerCase()} ${speedInfo.games === 1 ? "game" : "games"}, so your twin's openings come from all ${info.games} of your games.`,
                `С таким контролем у тебя всего ${gamesRu(speedInfo.games)}, поэтому дебюты двойник берёт из всех твоих партий (${info.games}).`,
              )}
            </p>
          )}
        </section>

        <section>
          <h2 className="heading-xl">{t("Level", "Уровень")}</h2>
          <p className="text-sm text-ink/80">
            {info.safety_check
              ? t(
                  "Twin plays at your rating, mistakes included. +100 and +200 open like you, then play like a stronger player, and a quick safety check by a chess engine stops them from playing blunders (+100) or mistakes and blunders (+200).",
                  "Двойник играет в твою силу, вместе с ошибками. +100 и +200 начинают партию как ты, а дальше играют как более сильный игрок, и шахматный движок быстро проверяет их ходы, чтобы не было зевков (+100) или ошибок и зевков (+200).",
                )
              : t(
                  "Twin plays at your rating. +100 and +200 are stronger versions of you: same openings, stronger moves.",
                  "Двойник играет в твою силу. +100 и +200 это более сильные версии тебя: те же дебюты, но ходы сильнее.",
                )}
          </p>
          <Choices
            value={level}
            onChange={(v) => setLevel(v as LevelKey)}
            options={speedInfo.levels.map((l) => ({ value: l.key, label: `${levelName(l.key, t)} · ${l.elo}` }))}
          />
          {levelInfo.same_as && (
            <p className="mt-2 text-sm text-ink/80">
              {t(
                `Maia-2 groups all players ${levelInfo.elo >= 2000 ? "rated 2000 and up" : "rated under 1100"} together, so this level picks moves like ${levelName(levelInfo.same_as, t)}`,
                `Для Maia-2 все игроки с рейтингом ${levelInfo.elo >= 2000 ? "от 2000" : "ниже 1100"} это одна группа, поэтому ходы здесь выбираются так же, как на уровне «${levelName(levelInfo.same_as, t)}»`,
              )}
              {info.safety_check
                ? t(": only its safety check makes it stronger.", ": сильнее этот уровень только за счёт проверки ходов.")
                : "."}
            </p>
          )}
          {(levelInfo.beginner_chance ?? 0) > 0 && (
            <p className="mt-2 text-sm text-ink/80">
              {t(
                `Maia-2 has one group for all players rated under 1100, and on its own it makes about as many mistakes as a Chess.com player rated 800. To play more like ${levelInfo.elo}, this level picks one of Maia-2's weaker ideas on purpose in about 1 of every ${mistakeEvery} moves, like players at that rating do`,
                `Для Maia-2 все игроки с рейтингом ниже 1100 это одна группа, и сама она ошибается примерно как игрок Chess.com с рейтингом 800. Чтобы играть ближе к ${levelInfo.elo}, этот уровень примерно раз в ${mistakeEvery} ${plural(mistakeEvery, "ход", "хода", "ходов")} нарочно выбирает идею Maia-2 послабее, как и игроки с таким рейтингом`,
              )}
              {levelInfo.key === "twin"
                ? "."
                : t(" (its safety check lets these through).", " (проверка ходов такие ошибки пропускает).")}
            </p>
          )}
        </section>

        <section>
          <h2 className="heading-xl">{t("Your colour", "Твой цвет")}</h2>
          <Choices
            value={colorChoice}
            onChange={(v) => setColorChoice(v as ColorChoice)}
            options={[
              { value: "white", label: t("White", "Белые") },
              { value: "black", label: t("Black", "Чёрные") },
              { value: "random", label: t("Random", "Случайно") },
            ]}
          />
        </section>

        <div>
          <button
            type="button"
            onClick={newGame}
            className="rounded-lg bg-action px-6 py-3 font-semibold text-on-action hover:bg-action/90"
          >
            {running ? t("New game", "Новая партия") : t("Start game", "Начать партию")}
          </button>
          {running && !end && (
            <p className="mt-2 text-sm text-muted">
              {t(
                "Starting a new game ends this one. New settings apply to the next game.",
                "Новая партия закончит эту. Новые настройки начнут действовать со следующей партии.",
              )}
            </p>
          )}
        </div>

        <section>
          <h2 className="heading-xl">{t("Moves", "Ходы")}</h2>
          <p className="mb-2 text-sm text-ink/80">
            {t("Every twin move is labelled:", "Каждый ход двойника помечен:")} <SourceBadge source="book" />{" "}
            {t("means you played this move yourself in this position;", "значит, что в этой позиции так ходишь ты;")}{" "}
            <SourceBadge source="maia" />{" "}
            {t(
              "means Maia-2, an AI trained on millions of human games, picked a move a player of your rating would make.",
              "значит, что ход выбрала Maia-2: ИИ, обученный на миллионах партий людей. Она ходит как игрок с твоим рейтингом.",
            )}
          </p>
          <MoveList moves={moves} ratings={labels} />
        </section>
      </div>
    </div>
  );
}

/** "Show move ratings": a switch, and what each mark means while it's on. */
function RatingsSwitch({
  on,
  onChange,
  unavailable,
}: {
  on: boolean;
  onChange: (on: boolean) => void;
  unavailable: boolean;
}) {
  const t = useT();
  return (
    <div className="mt-6 max-w-[560px]" id="move-ratings">
      <button
        type="button"
        role="switch"
        data-switch="ratings" // for the browser check: the Look panel has a switch too
        aria-checked={on}
        onClick={() => onChange(!on)}
        className="flex items-center gap-3 font-semibold"
      >
        <span className={`flex h-7 w-12 items-center rounded-full p-1 transition-colors ${on ? "bg-win" : "bg-muted"}`}>
          <span className={`size-5 rounded-full bg-paper transition-transform ${on ? "translate-x-5" : ""}`} />
        </span>
        {t("Show move ratings", "Показывать оценки ходов")}
      </button>
      <p className="mt-1 text-sm text-ink/80">
        {unavailable
          ? t(
              "Move ratings need the chess engine, and it isn't running on the server right now.",
              "Для оценок нужен шахматный движок, а он сейчас на сервере не работает.",
            )
          : t(
              "After every move, yours and your twin's, a chess engine says how good it was. It never shows a better move.",
              "После каждого хода, твоего и двойника, шахматный движок говорит, насколько он хорош. Ход получше он не подсказывает.",
            )}
      </p>
      {on && !unavailable && (
        <p className="mt-2 text-sm text-ink/80">
          {t(
            "Winning chances fit your rating: losing a pawn costs a beginner less than a master. Known opening moves, and moves in a game that's already won or lost, never count as a mistake or a blunder.",
            "Шансы на победу считаются для твоего рейтинга: потерянная пешка стоит новичку меньше, чем мастеру. Известные дебютные ходы и ходы в уже выигранной или проигранной партии не считаются ошибкой или зевком.",
          )}
        </p>
      )}
      {on && !unavailable && (
        <ul className="mt-3 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
          {Object.entries(RATINGS).map(([label, { name, meaning }]) => (
            <li key={label} className="grid grid-cols-[1.5rem_1fr]">
              <RatingMark label={label as RatingLabel} />
              <span>
                <strong>{t(...name)}</strong>: {t(...meaning)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** A row of toggle buttons (like radio buttons). */
function Choices({
  value,
  onChange,
  options,
}: {
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <div className="mt-2 flex flex-wrap gap-2">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={o.value === value}
          onClick={() => onChange(o.value)}
          className={`rounded-lg border-2 px-3 py-1.5 text-sm font-semibold ${
            o.value === value ? "border-ink bg-action text-on-action" : "border-ink/20 hover:border-ink"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
