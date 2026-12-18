// GET /api/report/{platform}/{username}/brilliant → brilliant moves in the player's newest games (or "measuring").

import { forwardToApi } from "@/lib/twin";

export async function GET(request: Request, { params }: RouteContext<"/api/report/[platform]/[username]/brilliant">) {
  const { platform, username } = await params;
  if (platform !== "lichess" && platform !== "chesscom") {
    return Response.json({ detail: "Unknown site" }, { status: 404 });
  }
  return forwardToApi(`/report/${platform}/${encodeURIComponent(decodeURIComponent(username))}/brilliant`, request);
}
