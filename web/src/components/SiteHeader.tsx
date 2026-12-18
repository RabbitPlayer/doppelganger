import Link from "next/link";

import { LanguageSwitch } from "./Language";

/** The top row of every page: the logo (not on the home page, which has the big one) and the EN / RU switch. */
export function SiteHeader({ logo = true }: { logo?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-4">
      {logo ? (
        <Link href="/" className="heading-lg">
          Doppelganger
        </Link>
      ) : (
        <span />
      )}
      <LanguageSwitch />
    </div>
  );
}
