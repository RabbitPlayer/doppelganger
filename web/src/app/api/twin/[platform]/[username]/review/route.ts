// POST /api/twin/{platform}/{username}/review → the after-game review from the Python backend.
// The browser sends { speed, you, moves, from_ply } (the finished game); nothing is stored.

import { forwardToApi } from "@/lib/twin";

export async function POST(request: Request, { params }: RouteContext<"/api/twin/[platform]/[username]/review">) {
  const { platform, username } = await params;
  if (platform !== "lichess" && platform !== "chesscom") {
    return Response.json({ detail: "Unknown site" }, { status: 404 });
  }
  const name = encodeURIComponent(decodeURIComponent(username));
  return forwardToApi(`/twin/${platform}/${name}/review`, request, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
}
