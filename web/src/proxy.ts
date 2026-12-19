// Picks the language of every page. Addresses stay the same in both languages (/report/lichess/name); inside, the
// request goes on to /en/... or /ru/... (app/[lang]).
// 1. your RU / EN choice (a cookie), 2. the browser's language, 3. English.
// Chat apps that fetch a link preview have no choice and no language of their own: they get the ?lang= that
// "Copy link" puts into links copied from the Russian site.

import { type NextRequest, NextResponse } from "next/server";

import { browserLang, isLang, type Lang, LANG_COOKIE } from "@/lib/i18n";

const PREVIEW_BOTS = /bot|crawl|spider|preview|facebookexternalhit|whatsapp|slack|discord|vkshare|skype/i;

function pickLang(request: NextRequest): Lang {
  const chosen = request.cookies.get(LANG_COOKIE)?.value;
  if (isLang(chosen)) return chosen;
  const accepted = request.headers.get("accept-language");
  const inLink = request.nextUrl.searchParams.get("lang");
  if (isLang(inLink) && (!accepted || PREVIEW_BOTS.test(request.headers.get("user-agent") ?? ""))) return inLink;
  return browserLang(accepted) ?? "en";
}

export function proxy(request: NextRequest) {
  const url = request.nextUrl.clone();
  if (isLang(url.pathname.split("/")[1])) return NextResponse.next(); // already /en/... or /ru/... (preview images)
  url.pathname = `/${pickLang(request)}${url.pathname === "/" ? "" : url.pathname}`;
  return NextResponse.rewrite(url);
}

export const config = {
  // Not for our own data routes, Next.js files, the icon, the chess pieces and theme pictures, or the card picture (it
  // gets its language as ?lang=).
  matcher: ["/((?!api/|_next/|favicon.ico|pieces/|themes/|report/[^/]+/[^/]+/card).*)"],
};
