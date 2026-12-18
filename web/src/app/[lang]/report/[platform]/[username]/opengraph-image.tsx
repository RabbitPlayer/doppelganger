// The preview picture shown when someone pastes a report link into WhatsApp, X, Discord, etc.

import { CARD_SIZE, renderCard, renderFallbackCard } from "@/lib/card";
import { isLang } from "@/lib/i18n";
import { fetchBrilliantCount, fetchReport } from "@/lib/report";

export const size = CARD_SIZE;
export const contentType = "image/png";
export const alt = "Doppelganger Style Report card";

export default async function Image({
  params,
}: {
  params: Promise<{ lang: string; platform: string; username: string }>;
}) {
  const { lang: value, platform, username } = await params;
  const lang = isLang(value) ? value : "en";
  if (platform !== "lichess" && platform !== "chesscom") return renderFallbackCard(lang);
  const result = await fetchReport(platform, decodeURIComponent(username), lang);
  if (!result.ok || result.report.empty) return renderFallbackCard(lang);
  return renderCard(result.report, lang, null, {}, await fetchBrilliantCount(platform, decodeURIComponent(username)));
}
