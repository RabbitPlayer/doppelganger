import type { Metadata } from "next";
import { Onest, Unbounded } from "next/font/google";
import "../globals.css";

import { LanguageProvider } from "@/components/Language";
import { LANGS } from "@/lib/i18n";
import { getLang, getT } from "@/lib/serverLang";

// Both fonts have full Russian (Cyrillic) letters. Headings and the logo: Unbounded. Body text: Onest.
const unbounded = Unbounded({ variable: "--font-unbounded", subsets: ["latin", "cyrillic"] });
const onest = Onest({ variable: "--font-onest", subsets: ["latin", "cyrillic"] });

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
    <html lang={lang} className={`${unbounded.variable} ${onest.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col font-sans">
        <LanguageProvider lang={lang}>{children}</LanguageProvider>
      </body>
    </html>
  );
}
