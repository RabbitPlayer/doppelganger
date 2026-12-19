import Link from "next/link";

import { LanguageSwitch } from "./Language";
import { LookPicker } from "./LookPicker";

/** The top row of every page: the logo (not on the home page, which has the big one), the look and the EN / RU switch. */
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
      <div className="flex items-center gap-2">
        <LookPicker />
        <LanguageSwitch />
      </div>
    </div>
  );
}
