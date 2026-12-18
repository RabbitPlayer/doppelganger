// GET /api/twin/{platform}/{username}/quality → the twin's move-match numbers (or "measuring").

import { forwardToApi } from "@/lib/twin";

export async function GET(request: Request, { params }: RouteContext<"/api/twin/[platform]/[username]/quality">) {
  const { platform, username } = await params;
  if (platform !== "lichess" && platform !== "chesscom") {
    return Response.json({ detail: "Unknown site" }, { status: 404 });
  }
  return forwardToApi(`/twin/${platform}/${encodeURIComponent(decodeURIComponent(username))}/quality`, request);
}
