// The shareable Style Report card: a 1200×630 PNG for social posts and link previews.
// Drawn with Next.js's built-in ImageResponse, which supports flexbox but not grid.

import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";

import { displayEms } from "./displayWidth";
import { PLATFORM_NAMES, type Report } from "./report";

export const CARD_SIZE = { width: 1200, height: 630 };

const INK = "#1b2a41";
const PAPER = "#f3f5f7";
const SQUARE = "#c9d3df";
const MUTED = "#566376";

// Fonts never change, so read them once when the server starts.
const assets = join(process.cwd(), "assets");
const fontsPromise = Promise.all([
  readFile(join(assets, "Unbounded-ExtraBold.ttf")),
  readFile(join(assets, "Unbounded-SemiBold.ttf")),
  readFile(join(assets, "Onest-Regular.ttf")),
  readFile(join(assets, "Onest-SemiBold.ttf")),
]);

async function fonts() {
  const [display, heading, regular, semibold] = await fontsPromise;
  return [
    { name: "Unbounded", data: display, weight: 800 as const, style: "normal" as const },
    { name: "Unbounded", data: heading, weight: 600 as const, style: "normal" as const },
    { name: "Onest", data: regular, weight: 400 as const, style: "normal" as const },
    { name: "Onest", data: semibold, weight: 600 as const, style: "normal" as const },
  ];
}

/** The time control the player plays most that has a rating, e.g. "Bullet". */
export function mainSpeed(report: Report): string | null {
  const bySpeed = [...report.results.by_speed].sort((a, b) => b.games - a.games);
  for (const bucket of bySpeed) {
    if (report.ratings.some((r) => r.speed === bucket.label)) return bucket.label;
  }
  return report.ratings[0]?.speed ?? null;
}

/** The rating to show on the card: the chosen time control if the player has it, else the most played one. */
export function cardRating(report: Report, speed?: string | null): { speed: string; rating: number } | null {
  const wanted = speed?.toLowerCase();
  const chosen = wanted && report.ratings.find((r) => r.speed.toLowerCase() === wanted);
  if (chosen) return chosen;
  const main = mainSpeed(report);
  return report.ratings.find((r) => r.speed === main) ?? null;
}

/** Biggest font size (up to 110px) at which the username fits on one line in the left half of the card. */
function nameSize(name: string) {
  const available = 640; // left column width minus padding, with a little room to spare
  return Math.max(24, Math.min(110, Math.floor(available / displayEms(name))));
}

export async function renderCard(
  report: Report,
  speed?: string | null,
  extraHeaders: Record<string, string> = {},
  brilliant: number | null = null, // brilliant moves in the newest games, once they've been looked for
) {
  const name = report.player.username;
  const site = PLATFORM_NAMES[report.player.platform];
  const rating = cardRating(report, speed);
  const top = report.train_first[0];
  const size = nameSize(name);

  return new ImageResponse(
    (
      <div style={{ display: "flex", width: "100%", height: "100%", background: PAPER, fontFamily: "Onest" }}>
        {/* Left: who you are */}
        <div style={{ display: "flex", flexDirection: "column", flex: 1, padding: "56px 48px 52px 64px" }}>
          <div style={{ fontSize: 26, fontWeight: 600, color: MUTED }}>Doppelganger Style Report</div>

          <div style={{ display: "flex", flexDirection: "column", marginTop: 28 }}>
            <div
              style={{ fontFamily: "Unbounded", fontWeight: 800, fontSize: size, lineHeight: 0.95, color: INK, letterSpacing: -2 }}
            >
              {name}
            </div>
            {/* The twin: a faded, flipped copy, cut off partway */}
            <div style={{ display: "flex", height: size * 0.56, overflow: "hidden" }}>
              <div
                style={{
                  fontFamily: "Unbounded",
                  fontWeight: 800,
                  fontSize: size,
                  lineHeight: 0.95,
                  color: INK,
                  letterSpacing: -2,
                  opacity: 0.13,
                  transform: "scaleY(-1)",
                }}
              >
                {name}
              </div>
            </div>
          </div>

          <div style={{ display: "flex", fontSize: 34, fontWeight: 600, color: INK, marginTop: 8 }}>
            {rating ? `${rating.speed} ${rating.rating} on ${site}` : `Plays on ${site}`}
          </div>
          <div style={{ display: "flex", fontFamily: "Unbounded", fontWeight: 600, fontSize: 36, color: INK, marginTop: 20, lineHeight: 1.2, letterSpacing: -1 }}>
            {report.style.label}
          </div>
          {brilliant !== null && brilliant > 0 && (
            <div style={{ display: "flex", alignItems: "center", fontSize: 26, color: INK, marginTop: 18 }}>
              <span
                style={{
                  fontFamily: "Unbounded",
                  fontWeight: 800,
                  background: "#2563c9",
                  color: PAPER,
                  borderRadius: 999,
                  padding: "2px 14px",
                  marginRight: 12,
                }}
              >
                !!
              </span>
              {`${brilliant} brilliant ${brilliant === 1 ? "move" : "moves"} in my last 20 games`}
            </div>
          )}
          <div style={{ display: "flex", flexDirection: "column", marginTop: "auto" }}>
            <div style={{ display: "flex", alignItems: "baseline", fontSize: 26, color: MUTED }}>
              <span style={{ fontFamily: "Unbounded", fontWeight: 600, fontSize: 36, color: INK, marginRight: 14 }}>
                {`${report.results.overall.score_pct}%`}
              </span>
              {`score in ${report.sample.games} games`}
            </div>
            <ResultBar report={report} />
            <div style={{ display: "flex", fontSize: 22, color: MUTED, marginTop: 10 }}>
              {`${report.results.overall.wins} won, ${report.results.overall.draws} drawn, ${report.results.overall.losses} lost`}
            </div>
          </div>
        </div>

        {/* Right: the number one thing to train */}
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            width: 430,
            background: INK,
            color: PAPER,
            padding: "56px 48px 52px 48px",
          }}
        >
          <div style={{ fontSize: 26, fontWeight: 600, color: SQUARE }}>
            {top ? "Number one thing to train" : "Biggest leak"}
          </div>
          <div style={{ display: "flex", fontFamily: "Unbounded", fontWeight: 600, fontSize: 34, lineHeight: 1.2, letterSpacing: -1, marginTop: 22 }}>
            {top ? top.title : "No big leaks found"}
          </div>
          <div style={{ display: "flex", fontSize: 25, lineHeight: 1.4, marginTop: 22, color: PAPER, opacity: 0.88 }}>
            {top ? top.why : "Solid all round. Time to play a stronger version of yourself."}
          </div>
          <div style={{ display: "flex", fontSize: 24, fontWeight: 600, color: SQUARE, marginTop: "auto" }}>
            Beat the better version of yourself.
          </div>
        </div>
      </div>
    ),
    { ...CARD_SIZE, fonts: await fonts(), headers: { "Cache-Control": "public, max-age=3600", ...extraHeaders } },
  );
}

/** Win / draw / loss bar, same colours as the website (blue, grey, orange). */
function ResultBar({ report }: { report: Report }) {
  const { wins, draws, losses } = report.results.overall;
  const parts = [
    { n: wins, color: "#2563c9" },
    { n: draws, color: "#a3adb8" },
    { n: losses, color: "#d9480f" },
  ].filter((p) => p.n > 0);
  return (
    <div style={{ display: "flex", width: "100%", height: 16, marginTop: 14 }}>
      {parts.map((p, i) => (
        <div
          key={p.color}
          style={{
            flexGrow: p.n,
            flexBasis: 0,
            height: "100%",
            background: p.color,
            marginLeft: i === 0 ? 0 : 3,
            borderTopLeftRadius: i === 0 ? 5 : 0,
            borderBottomLeftRadius: i === 0 ? 5 : 0,
            borderTopRightRadius: i === parts.length - 1 ? 5 : 0,
            borderBottomRightRadius: i === parts.length - 1 ? 5 : 0,
          }}
        />
      ))}
    </div>
  );
}

/** Plain card used when a report can't be built (e.g. unknown username in a link preview). */
export async function renderFallbackCard() {
  return new ImageResponse(
    (
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          width: "100%",
          height: "100%",
          background: PAPER,
          padding: 80,
          fontFamily: "Onest",
        }}
      >
        <div style={{ fontFamily: "Unbounded", fontWeight: 800, fontSize: 108, color: INK, letterSpacing: -3 }}>Doppelganger</div>
        <div style={{ fontSize: 40, fontWeight: 600, color: INK, marginTop: 24 }}>
          Beat the better version of yourself.
        </div>
      </div>
    ),
    { ...CARD_SIZE, fonts: await fonts() },
  );
}
