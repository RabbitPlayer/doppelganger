// POST /api/twin/{platform}/{username}/rate → live move ratings from the Python backend.
// The browser sends { speed, moves, plies, token } (the game so far); nothing is stored.

import { forwardToApi } from "@/lib/twin";

export async function POST(request: Request, { params }: RouteContext<"/api/twin/[platform]/[username]/rate">) {
  const { platform, username } = await params;
  if (platform !== "lichess" && platform !== "chesscom") {
    return Response.json({ detail: "Unknown site" }, { status: 404 });
  }
  const name = encodeURIComponent(decodeURIComponent(username));
  return forwardToApi(`/twin/${platform}/${name}/rate`, request, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
}
