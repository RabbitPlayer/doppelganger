import type { Metadata } from "next";
import { Onest, Unbounded } from "next/font/google";
import "./globals.css";

// Both fonts have full Russian (Cyrillic) letters. Headings and the logo: Unbounded. Body text: Onest.
const unbounded = Unbounded({ variable: "--font-unbounded", subsets: ["latin", "cyrillic"] });
const onest = Onest({ variable: "--font-onest", subsets: ["latin", "cyrillic"] });

// Full site address, needed so link previews can find the card image: SITE_URL if set (your own domain),
// else the address Vercel gives the live site, else your PC.
const vercelUrl = process.env.VERCEL_PROJECT_PRODUCTION_URL;
const siteUrl = process.env.SITE_URL ?? (vercelUrl ? `https://${vercelUrl}` : "http://localhost:3000");

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: "Doppelganger: beat the better version of yourself",
  description: "Enter your Lichess or Chess.com username and get a free Style Report of how you play.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${unbounded.variable} ${onest.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col font-sans">{children}</body>
    </html>
  );
}
