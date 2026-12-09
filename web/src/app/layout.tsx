import type { Metadata } from "next";
import { Bricolage_Grotesque, Public_Sans } from "next/font/google";
import "./globals.css";

const bricolage = Bricolage_Grotesque({ variable: "--font-bricolage", subsets: ["latin"] });
const publicSans = Public_Sans({ variable: "--font-public", subsets: ["latin"] });

export const metadata: Metadata = {
  // Full site address, needed so link previews can find the card image. Set SITE_URL when deployed.
  metadataBase: new URL(process.env.SITE_URL ?? "http://localhost:3000"),
  title: "Doppelganger: beat the better version of yourself",
  description: "Enter your Lichess or Chess.com username and get a free Style Report of how you play.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${bricolage.variable} ${publicSans.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col font-sans">{children}</body>
    </html>
  );
}
