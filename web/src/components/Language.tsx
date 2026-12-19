"use client";

import { createContext, useContext } from "react";

import { gameInProgress } from "@/lib/gameInProgress";
import { type Lang, LANG_COOKIE, LANGS, type Translate, translator } from "@/lib/i18n";

const LanguageContext = createContext<Lang>("en");

/** Tells every client component on the page which language it's in. */
export function LanguageProvider({ lang, children }: { lang: Lang; children: React.ReactNode }) {
  return <LanguageContext value={lang}>{children}</LanguageContext>;
}

export function useLang(): Lang {
  return useContext(LanguageContext);
}

export function useT(): Translate {
  return translator(useLang());
}

const NAMES: Record<Lang, string> = { en: "English", ru: "Русский" };

/** Remember the choice and load the same page again in that language. */
function choose(lang: Lang) {
  document.cookie = `${LANG_COOKIE}=${lang}; path=/; max-age=31536000; samesite=lax`;
  const url = new URL(window.location.href);
  url.pathname = url.pathname.replace(/^\/(en|ru)(?=\/|$)/, "") || "/";
  url.searchParams.delete("lang");
  if (url.href === window.location.href) window.location.reload();
  else window.location.assign(url.href);
}

/** The EN / RU switch, in the top right corner of every page. */
export function LanguageSwitch() {
  const current = useLang();
  const t = useT();
  return (
    <div role="group" aria-label={t("Language", "Язык")} className="inline-flex rounded-full bg-square p-1 text-sm font-semibold">
      {LANGS.map((lang) => (
        <button
          key={lang}
          type="button"
          lang={lang}
          aria-label={NAMES[lang]}
          title={NAMES[lang]}
          aria-pressed={lang === current}
          onClick={() => {
            if (lang === current) return;
            const question = t(
              "Changing the language ends the game on the board. Change it?",
              "При смене языка партия на доске пропадёт. Сменить язык?",
            );
            if (!gameInProgress.current || window.confirm(question)) choose(lang);
          }}
          className={`rounded-full px-3 py-1 ${lang === current ? "bg-action text-on-action" : "text-ink hover:bg-ink/10"}`}
        >
          {lang.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
