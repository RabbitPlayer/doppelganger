// POST /api/twin/{platform}/{username}/review/try → is this "Try again" move good? (Python backend)
// The browser sends { fen, move, played }.

import { forwardToApi } from "@/lib/twin";

export async function POST(request: Request, { params }: RouteContext<"/api/twin/[platform]/[username]/review/try">) {
  const { platform, username } = await params;
  if (platform !== "lichess" && platform !== "chesscom") {
    return Response.json({ detail: "Unknown site" }, { status: 404 });
  }
  const name = encodeURIComponent(decodeURIComponent(username));
  return forwardToApi(`/twin/${platform}/${name}/review/try`, request, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
}
