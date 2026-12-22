// GET /api/train/{platform}/{username} → mistakes from the player's newest games (more arrive while it's "scanning").

import { forwardToApi } from "@/lib/twin";

export async function GET(request: Request, { params }: RouteContext<"/api/train/[platform]/[username]">) {
  const { platform, username } = await params;
  if (platform !== "lichess" && platform !== "chesscom") {
    return Response.json({ detail: "Unknown site" }, { status: 404 });
  }
  return forwardToApi(`/train/${platform}/${encodeURIComponent(decodeURIComponent(username))}`, request);
}
