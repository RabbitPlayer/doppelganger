// Two languages, written side by side: t("English", "Русский"). No package and no keys, so both texts are always
// next to each other in the code. The backend does the same (api/app/lang.py).
// Russian style: «ты», and no past-tense verbs about the player (they would have to guess a gender).

export type Lang = "en" | "ru";
export const LANGS: readonly Lang[] = ["en", "ru"];
export const LANG_COOKIE = "lang"; // your RU / EN choice, kept for a year

export function isLang(value: unknown): value is Lang {
  return value === "en" || value === "ru";
}

export type Translate = <V>(english: V, russian: V) => V;
export type Words = readonly [english: string, russian: string];

const ENGLISH: Translate = (english) => english;
const RUSSIAN: Translate = (_english, russian) => russian;

export function translator(lang: Lang): Translate {
  return lang === "ru" ? RUSSIAN : ENGLISH;
}

/** Russian counting: 1 ход, 2 хода, 5 ходов, 11 ходов, 21 ход. Gives the word only. */
export function plural(n: number, one: string, few: string, many: string): string {
  const ten = n % 10;
  const hundred = n % 100;
  if (ten === 1 && hundred !== 11) return one;
  if (ten >= 2 && ten <= 4 && (hundred < 12 || hundred > 14)) return few;
  return many;
}

/** "1 партия", "2 партии", "5 партий". */
export function gamesRu(n: number): string {
  return `${n} ${plural(n, "партия", "партии", "партий")}`;
}

/** A number as it's written in each language: 0.6 / 0,6. */
export function decimal(n: number, t: Translate): string {
  return t(String(n), String(n).replace(".", ","));
}

/** Adds ?lang=ru to an address (English is the default and needs nothing). */
export function withLang(url: string, lang: Lang): string {
  return lang === "en" ? url : `${url}${url.includes("?") ? "&" : "?"}lang=${lang}`;
}

/** The ?lang= of a request the browser sent to one of our routes. */
export function langOf(request: Request): Lang {
  const lang = new URL(request.url).searchParams.get("lang");
  return isLang(lang) ? lang : "en";
}

/** The language a browser asks for first ("ru-RU,ru;q=0.9,en;q=0.8" → "ru"), out of the two we have. */
export function browserLang(acceptLanguage: string | null): Lang | null {
  if (!acceptLanguage) return null;
  const wanted = acceptLanguage
    .split(",")
    .map((part) => {
      const [tag, ...options] = part.trim().split(";");
      const q = options.map((o) => o.trim()).find((o) => o.startsWith("q="));
      return { lang: tag.slice(0, 2).toLowerCase(), q: q ? Number(q.slice(2)) || 0 : 1 };
    })
    .filter((w) => w.q > 0 && isLang(w.lang))
    .sort((a, b) => b.q - a.q);
  return (wanted[0]?.lang as Lang | undefined) ?? null;
}
