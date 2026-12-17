// The preview picture shown when someone pastes a report link into WhatsApp, X, Discord, etc.

import { CARD_SIZE, renderCard, renderFallbackCard } from "@/lib/card";
import { fetchBrilliantCount, fetchReport } from "@/lib/report";

export const size = CARD_SIZE;
export const contentType = "image/png";
export const alt = "Doppelganger Style Report card";

export default async function Image({ params }: { params: Promise<{ platform: string; username: string }> }) {
  const { platform, username } = await params;
  if (platform !== "lichess" && platform !== "chesscom") return renderFallbackCard();
  const result = await fetchReport(platform, decodeURIComponent(username));
  if (!result.ok || result.report.empty) return renderFallbackCard();
  return renderCard(result.report, null, {}, await fetchBrilliantCount(platform, decodeURIComponent(username)));
}
