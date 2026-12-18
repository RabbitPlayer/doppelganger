// Live move ratings: what each label looks like, and asking the server to rate moves.
// The rules are the server's (api/app/twin/move_ratings.py), the same ones the after-game review uses.

export type RatingLabel = "brilliant" | "great" | "best" | "good" | "inaccuracy" | "mistake" | "blunder";

// The mark tells the labels apart without colour. All colours are readable on white and under white text.
export const RATINGS: Record<RatingLabel, { mark: string; name: string; color: string; meaning: string }> = {
  brilliant: { mark: "!!", name: "Brilliant", color: "#0e7490", meaning: "a good sacrifice few players would find" },
  great: { mark: "!", name: "Great", color: "#2563c9", meaning: "the only good move" },
  best: { mark: "★", name: "Best", color: "#1b2a41", meaning: "as good as the engine's choice" },
  good: { mark: "✓", name: "Good", color: "#566376", meaning: "nearly as good as the best move" },
  inaccuracy: { mark: "?!", name: "Inaccuracy", color: "#a16207", meaning: "lost 5 to 10% of the winning chances" },
  mistake: { mark: "?", name: "Mistake", color: "#c2410c", meaning: "lost 10 to 15%" },
  blunder: { mark: "??", name: "Blunder", color: "#b91c1c", meaning: "lost 15% or more" },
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
): Promise<RatingsAnswer> {
  const response = await fetch(`/api/twin/${platform}/${encodeURIComponent(username)}/rate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(game),
  });
  if (!response.ok) throw new Error(`rating failed (${response.status})`);
  return response.json();
}
