// POST /api/twin/{platform}/{username}/move → asks the Python backend for the twin's next move.
// The browser sends { speed, level, moves } (the game so far); nothing is stored.

import { forwardToApi } from "@/lib/twin";

export async function POST(request: Request, { params }: RouteContext<"/api/twin/[platform]/[username]/move">) {
  const { platform, username } = await params;
  if (platform !== "lichess" && platform !== "chesscom") {
    return Response.json({ detail: "Unknown site" }, { status: 404 });
  }
  const name = encodeURIComponent(decodeURIComponent(username));
  return forwardToApi(`/twin/${platform}/${name}/move`, request, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
}
