import { useEffect, useRef, useState } from "react";

import { fetchRatings, type RatingLabel } from "@/lib/ratings";

import { useLang } from "../Language";

type Game = { platform: string; username: string; speed: string; moves: string[]; token: string | null };

/** Every move's key is the game up to and including it, so a rating can never land on another game's move:
 *  "New game" starts clean, and "Play on from here" keeps the ratings of the moves before that point. */
function keyOf(speed: string, moves: string[], ply: number) {
  return `${speed}:${moves.slice(0, ply + 1).join(" ")}`;
}

/** While `on`, rates every move of the game that hasn't been rated yet. Returns one entry per move (null: not yet). */
export function useMoveRatings(on: boolean, { platform, username, speed, moves, token }: Game) {
  const [ratings, setRatings] = useState<Record<string, RatingLabel>>({});
  const [unavailable, setUnavailable] = useState(false);
  const lang = useLang();
  const asked = useRef(new Set<string>());
  const game = moves.join(" ");

  useEffect(() => {
    if (!on || !game || unavailable) return;
    const list = game.split(" ");
    const plies = list.map((_, ply) => ply).filter((ply) => !asked.current.has(keyOf(speed, list, ply)));
    if (plies.length === 0) return;
    const keys = plies.map((ply) => keyOf(speed, list, ply));
    keys.forEach((key) => asked.current.add(key));
    const askAgainNextMove = () => keys.forEach((key) => asked.current.delete(key));
    fetchRatings(platform, username, { speed, moves: list, plies, token }, lang)
      .then((answer) => {
        if (answer.status === "no_engine") setUnavailable(true);
        else if (answer.status === "engine_failed") askAgainNextMove();
        else {
          setRatings((old) => ({
            ...old,
            ...Object.fromEntries(answer.ratings.map((r) => [keyOf(speed, list, r.ply), r.label])),
          }));
        }
      })
      .catch(askAgainNextMove);
  }, [on, game, speed, token, platform, username, unavailable, lang]);

  return { labels: on ? moves.map((_, ply) => ratings[keyOf(speed, moves, ply)] ?? null) : [], unavailable };
}
