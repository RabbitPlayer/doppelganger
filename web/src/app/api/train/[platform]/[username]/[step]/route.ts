// POST /api/train/{platform}/{username}/{try|show|move} → one step of training a mistake (Python backend).
// The browser sends the mistake with its stamp; nothing is stored.

import { forwardToApi } from "@/lib/twin";

export async function POST(request: Request, { params }: RouteContext<"/api/train/[platform]/[username]/[step]">) {
  const { platform, username, step } = await params;
  if ((platform !== "lichess" && platform !== "chesscom") || !["try", "show", "move"].includes(step)) {
    return Response.json({ detail: "Unknown address" }, { status: 404 });
  }
  const name = encodeURIComponent(decodeURIComponent(username));
  return forwardToApi(`/train/${platform}/${name}/${step}`, request, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
}
