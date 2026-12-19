"use client";

import Link from "next/link";
import { useSyncExternalStore } from "react";

import { BOARDS, type BoardName, effectsOn, FIRST_LOOK, getLook, onLookChange, PIECE_SETS, type PieceSet, setLook, shown, type ThemeName, THEMES } from "@/lib/look";

import { useT } from "./Language";

/** The "Look" button at the top of every page, and its panel: board colours and pieces. A choice shows at once (also
 *  in the middle of a game) and is remembered in this browser. */
export function LookPicker() {
  const t = useT();
  const look = useSyncExternalStore(onLookChange, getLook, () => FIRST_LOOK);
  const effects = useSyncExternalStore(onLookChange, effectsOn, () => false);
  const now = shown(look);
  return (
    <>
      <button
        type="button"
        popoverTarget="look-panel"
        className="inline-flex items-center gap-2 rounded-full bg-square py-1 pr-3 pl-1 text-sm font-semibold hover:bg-ink/15"
      >
        <span className="size-7 overflow-hidden rounded-full" aria-hidden="true">
          <Squares />
        </span>
        {t("Look", "Вид")}
      </button>
      <div
        id="look-panel"
        popover="auto"
        role="dialog"
        aria-label={t("Look", "Вид")}
        className="fixed inset-x-0 top-auto bottom-0 m-0 max-h-[52dvh] w-full max-w-none overflow-y-auto rounded-t-2xl border-2 border-ink/15 bg-paper p-5 text-ink shadow-2xl sm:inset-x-auto sm:top-16 sm:right-6 sm:bottom-auto sm:max-h-[80dvh] sm:w-[25rem] sm:rounded-2xl"
      >
        <Options
          title={t("Theme", "Тема")}
          names={Object.keys(THEMES) as ThemeName[]}
          current={now.theme}
          label={(name) => t(...THEMES[name].name)}
          onPick={(theme) => setLook({ theme, board: null, pieces: null })} // a theme brings its own board and pieces
          sample={(name) => (
            <span data-theme={name} data-board={THEMES[name].board} className="grid h-full grid-cols-2 bg-paper">
              <span className="flex items-center justify-center font-display text-xl leading-none font-extrabold text-ink">D</span>
              <Squares />
            </span>
          )}
        />
        <Options
          title={t("Board", "Доска")}
          names={Object.keys(BOARDS) as BoardName[]}
          current={now.board}
          label={(name) => t(...BOARDS[name].name)}
          onPick={(board) => setLook({ board })}
          sample={(name) => (
            <span data-board={name} className="block h-full">
              <Squares />
            </span>
          )}
        />
        <Options
          title={t("Pieces", "Фигуры")}
          names={Object.keys(PIECE_SETS) as PieceSet[]}
          current={now.pieces}
          label={(name) => t(...PIECE_SETS[name].name)}
          onPick={(pieces) => setLook({ pieces })}
          sample={(name) => (
            <span data-pieces={name} className="grid h-full grid-cols-2">
              <span style={{ background: "var(--board-dark)" }}>
                <span className="piece" data-p="wN" />
              </span>
              <span style={{ background: "var(--board-light)" }}>
                <span className="piece" data-p="bN" />
              </span>
            </span>
          )}
        />
        <button
          type="button"
          role="switch"
          aria-checked={effects}
          onClick={() => setLook({ effects: !effects })}
          className="mt-5 flex items-center gap-3 text-left font-semibold"
        >
          <span className={`flex h-7 w-12 shrink-0 items-center rounded-full p-1 transition-colors ${effects ? "bg-win" : "bg-muted"}`}>
            <span className={`size-5 rounded-full bg-paper transition-transform ${effects ? "translate-x-5" : ""}`} />
          </span>
          <span>
            {t("Effects", "Эффекты")}
            <span className="block text-sm font-normal text-ink/80">
              {t("Sparks for a brilliant move, for example. Pieces always glide.", "Например, искры за блестящий ход. Фигуры всегда двигаются плавно.")}
            </span>
          </span>
        </button>
        <p className="mt-5 text-sm text-muted">
          {t("Remembered in this browser.", "Выбор запоминается в этом браузере.")}{" "}
          <Link href="/credits" className="underline">
            {t("Who drew the pieces", "Кто нарисовал фигуры")}
          </Link>
        </p>
      </div>
    </>
  );
}

/** Four squares of a board. */
function Squares() {
  return (
    <span
      className="block h-full w-full"
      style={{ background: "conic-gradient(var(--board-dark) 25%, var(--board-light) 0 50%, var(--board-dark) 0 75%, var(--board-light) 0)" }}
    />
  );
}

function Options<Name extends string>({
  title,
  names,
  current,
  label,
  sample,
  onPick,
}: {
  title: string;
  names: Name[];
  current: Name;
  label: (name: Name) => string;
  sample: (name: Name) => React.ReactNode;
  onPick: (name: Name) => void;
}) {
  return (
    <section className="mt-5 first:mt-0">
      <h2 className="heading-lg">{title}</h2>
      <div className="mt-2 grid grid-cols-[repeat(auto-fill,minmax(5.25rem,1fr))] gap-2">
        {names.map((name) => (
          <button
            key={name}
            type="button"
            data-look={name}
            aria-pressed={name === current}
            onClick={() => onPick(name)}
            className={`rounded-xl border-2 p-1.5 text-center text-sm font-semibold ${
              name === current ? "border-win bg-win/10" : "border-ink/15 hover:border-ink"
            }`}
          >
            <span className="mb-1 block aspect-[2/1] overflow-hidden rounded-md" aria-hidden="true">
              {sample(name)}
            </span>
            {label(name)}
          </button>
        ))}
      </div>
    </section>
  );
}
