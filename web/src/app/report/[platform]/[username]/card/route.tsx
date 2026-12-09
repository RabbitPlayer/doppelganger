// GET /report/{platform}/{username}/card → the Style Report as a PNG.
// Add ?download=1 to make the browser save it as a file.

import { renderCard } from "@/lib/card";
import { fetchReport } from "@/lib/report";

export async function GET(request: Request, { params }: RouteContext<"/report/[platform]/[username]/card">) {
  const { platform, username: raw } = await params;
  if (platform !== "lichess" && platform !== "chesscom") {
    return new Response("Unknown site", { status: 404 });
  }
  const username = decodeURIComponent(raw);
  const result = await fetchReport(platform, username);
  if (!result.ok) return new Response(result.message, { status: result.status });
  if (result.report.empty) return new Response("No games to show", { status: 404 });

  const download = new URL(request.url).searchParams.has("download");
  const fileName = `${username}-doppelganger-style.png`.replace(/[^A-Za-z0-9_.-]/g, "_");
  return renderCard(
    result.report,
    download ? { "Content-Disposition": `attachment; filename="${fileName}"` } : {},
  );
}
