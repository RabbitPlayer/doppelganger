// GET /report/{platform}/{username}/card → the Style Report as a PNG.
// Add ?speed=blitz (bullet, blitz, rapid…) to pick which rating is shown; the default is the most played one.
// Add ?download=1 to make the browser save it as a file.

import { renderCard } from "@/lib/card";
import { fetchBrilliantCount, fetchReport } from "@/lib/report";

export async function GET(request: Request, { params }: RouteContext<"/report/[platform]/[username]/card">) {
  const { platform, username: raw } = await params;
  if (platform !== "lichess" && platform !== "chesscom") {
    return new Response("Unknown site", { status: 404 });
  }
  const username = decodeURIComponent(raw);
  const result = await fetchReport(platform, username);
  if (!result.ok) return new Response(result.message, { status: result.status });
  if (result.report.empty) return new Response("No games to show", { status: 404 });

  const query = new URL(request.url).searchParams;
  const download = query.has("download");
  const fileName = `${username}-doppelganger-style.png`.replace(/[^A-Za-z0-9_.-]/g, "_");
  return renderCard(
    result.report,
    query.get("speed"),
    download ? { "Content-Disposition": `attachment; filename="${fileName}"` } : {},
    await fetchBrilliantCount(platform, username),
  );
}
