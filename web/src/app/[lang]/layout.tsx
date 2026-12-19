import type { Metadata } from "next";
import { Cormorant_Unicase, Dela_Gothic_One, Jura, Onest, Ruslan_Display, Unbounded, Yeseva_One } from "next/font/google";
import "../globals.css";

import { LanguageProvider } from "@/components/Language";
import { LANGS } from "@/lib/i18n";
import { LOOK_SCRIPT } from "@/lib/look";
import { getLang, getT } from "@/lib/serverLang";

// Both fonts have full Russian (Cyrillic) letters. Headings and the logo: Unbounded. Body text: Onest.
const unbounded = Unbounded({ variable: "--font-unbounded", subsets: ["latin", "cyrillic"] });
const onest = Onest({ variable: "--font-onest", subsets: ["latin", "cyrillic"] });
// Heading fonts of the themes (app/themes.css). Not preloaded: a browser downloads one only when its theme is on.
const cormorant = Cormorant_Unicase({ variable: "--font-cormorant", subsets: ["latin", "cyrillic"], weight: "700", preload: false });
const ruslan = Ruslan_Display({ variable: "--font-ruslan", subsets: ["latin", "cyrillic"], weight: "400", preload: false });
const yeseva = Yeseva_One({ variable: "--font-yeseva", subsets: ["latin", "cyrillic"], weight: "400", preload: false });
const jura = Jura({ variable: "--font-jura", subsets: ["latin", "cyrillic"], weight: "700", preload: false });
const dela = Dela_Gothic_One({ variable: "--font-dela", subsets: ["latin", "cyrillic"], weight: "400", preload: false });
const FONTS = [unbounded, onest, cormorant, ruslan, yeseva, jura, dela].map((font) => font.variable).join(" ");

// Full site address, needed so link previews can find the card image: SITE_URL if set (your own domain),
// else the address Vercel gives the live site, else your PC.
const vercelUrl = process.env.VERCEL_PROJECT_PRODUCTION_URL;
const siteUrl = process.env.SITE_URL ?? (vercelUrl ? `https://${vercelUrl}` : "http://localhost:3000");

export function generateStaticParams() {
  return LANGS.map((lang) => ({ lang }));
}

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    metadataBase: new URL(siteUrl),
    title: t("Doppelganger: beat the better version of yourself", "Doppelganger: обыграй лучшую версию себя"),
    description: t(
      "Enter your Lichess or Chess.com username and get a free Style Report of how you play.",
      "Введи свой ник на Lichess или Chess.com и получи бесплатный отчёт о том, как ты играешь.",
    ),
  };
}

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const lang = await getLang();
  return (
    // suppressHydrationWarning: the script below adds the saved look to <html> before React starts
    <html lang={lang} className={`${FONTS} h-full antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: LOOK_SCRIPT }} />
      </head>
      <body className="min-h-full flex flex-col font-sans">
        <LanguageProvider lang={lang}>{children}</LanguageProvider>
      </body>
    </html>
  );
}
