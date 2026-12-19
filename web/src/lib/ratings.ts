// Live move ratings: what each label looks like, and asking the server to rate moves.
// The rules are the server's (api/app/twin/move_ratings.py), the same ones the after-game review uses.

import { type Lang, type Words, withLang } from "./i18n";

export type RatingLabel = "brilliant" | "great" | "best" | "good" | "inaccuracy" | "mistake" | "blunder";

// The mark tells the labels apart without colour. The colours are in app/looks.css and themes.css.
export const RATINGS: Record<RatingLabel, { mark: string; name: Words; color: string; meaning: Words }> = {
  brilliant: { mark: "!!", name: ["Brilliant", "Блестящий ход"], color: "var(--rate-brilliant)", meaning: ["a good sacrifice few players would find", "хорошая жертва, которую мало кто нашёл бы"] },
  great: { mark: "!", name: ["Great", "Отличный ход"], color: "var(--rate-great)", meaning: ["the only good move", "единственный хороший ход"] },
  best: { mark: "★", name: ["Best", "Лучший ход"], color: "var(--rate-best)", meaning: ["as good as the engine's choice", "не хуже выбора движка"] },
  good: { mark: "✓", name: ["Good", "Хороший ход"], color: "var(--rate-good)", meaning: ["nearly as good as the best move", "почти как лучший"] },
  inaccuracy: { mark: "?!", name: ["Inaccuracy", "Неточность"], color: "var(--rate-inaccuracy)", meaning: ["lost 5 to 10% of the winning chances", "минус 5–10% шансов на победу"] },
  mistake: { mark: "?", name: ["Mistake", "Ошибка"], color: "var(--rate-mistake)", meaning: ["lost 10 to 20%", "минус 10–20%"] },
  blunder: { mark: "??", name: ["Blunder", "Зевок"], color: "var(--rate-blunder)", meaning: ["lost 20% or more", "минус 20% или больше"] },
};

export type RatingsAnswer = {
  status: "ok" | "no_engine" | "engine_failed";
  ratings: { ply: number; label: RatingLabel }[];
};

/** Ask for the ratings of these plies (half-moves, 0 = White's first) of a game played here. */
export async function fetchRatings(
  platform: string,
  username: string,
  game: { speed: string; moves: string[]; plies: number[]; token: string | null },
  lang: Lang,
): Promise<RatingsAnswer> {
  const response = await fetch(withLang(`/api/twin/${platform}/${encodeURIComponent(username)}/rate`, lang), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(game),
  });
  if (!response.ok) throw new Error(`rating failed (${response.status})`);
  return response.json();
}
