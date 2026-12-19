import type { Metadata } from "next";

import { SiteHeader } from "@/components/SiteHeader";
import { PIECE_SETS } from "@/lib/look";
import { getT } from "@/lib/serverLang";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return { title: t("Credits: Doppelganger", "Авторы: Doppelganger") };
}

/** Who made the things we use: chess pieces, fonts, the chess programs. */
export default async function Credits() {
  const t = await getT();
  const others = [
    { name: "Maia-2", what: t("the human-like chess AI behind your twin", "ИИ, который играет как человек: основа двойника"), licence: "MIT", link: "https://github.com/CSSLab/maia2" },
    { name: "Stockfish", what: t("the chess engine that judges moves", "шахматный движок, который оценивает ходы"), licence: "GPL-3.0", link: "https://stockfishchess.org" },
    { name: "lichess-org/chess-openings", what: t("the list of known openings", "список известных дебютов"), licence: "CC0 1.0", link: "https://github.com/lichess-org/chess-openings" },
    { name: "react-chessboard", what: t("the board you play on", "доска, на которой ты играешь"), licence: "MIT", link: "https://github.com/Clariity/react-chessboard" },
    { name: "Unbounded, Onest", what: t("the fonts", "шрифты"), licence: "OFL 1.1", link: "https://fonts.google.com" },
  ];
  return (
    <div className="mx-auto w-full max-w-3xl flex-1 px-6 py-6">
      <SiteHeader />
      <main className="pt-8 pb-12">
        <h1 className="heading-3xl">{t("Credits", "Авторы")}</h1>
        <p className="mt-2 text-ink/80">
          {t(
            "Doppelganger uses free work by other people. Thank you! Every licence here allows this use.",
            "Doppelganger использует бесплатные работы других людей. Спасибо им! Все эти лицензии разрешают такое использование.",
          )}
        </p>

        <h2 className="mt-8 heading-xl">{t("Chess pieces", "Шахматные фигуры")}</h2>
        <ul className="mt-3 divide-y divide-ink/10">
          {Object.entries(PIECE_SETS).map(([set, { name, author, licence, link }]) => (
            <li key={set} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2">
              <span data-pieces={set} className="flex" aria-hidden="true">
                {["wK", "wN", "bQ", "bP"].map((piece) => (
                  <span key={piece} className="size-9">
                    <span className="piece" data-p={piece} />
                  </span>
                ))}
              </span>
              <span>
                <strong>{t(...name)}</strong>:{" "}
                <a href={link} className="underline">
                  {author}
                </a>{" "}
                <span className="text-muted">({licence})</span>
              </span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-sm text-ink/80">
          {t(
            "We put the drawings of each set into one file and gave the themes' own sets new colours. All but the Classic set come from Lichess's open collection.",
            "Мы собрали рисунки каждого набора в один файл, а наборы для тем перекрасили. Все наборы, кроме «Классики», взяты из открытой коллекции Lichess.",
          )}{" "}
          <a href="/pieces/LICENSES.txt" className="underline">
            {t("Full licence texts", "Полные тексты лицензий")}
          </a>
        </p>

        <h2 className="mt-8 heading-xl">{t("Everything else", "Всё остальное")}</h2>
        <ul className="mt-3 space-y-2">
          {others.map(({ name, what, licence, link }) => (
            <li key={name}>
              <a href={link} className="font-semibold underline">
                {name}
              </a>
              : {what} <span className="text-muted">({licence})</span>
            </li>
          ))}
        </ul>
      </main>
    </div>
  );
}
