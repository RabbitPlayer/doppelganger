// Russian for the row labels the backend sends in English. They stay English in the data, because the hints under the
// rows are looked up by them; only what's shown changes. Opening names already come in the reader's language.

import type { Translate } from "./i18n";

const LABELS_RU: Record<string, string> = {
  White: "Белые",
  Black: "Чёрные",
  Bullet: "Пуля",
  Blitz: "Блиц",
  Rapid: "Рапид",
  Classical: "Классика",
  Daily: "По переписке",
  "50+ points higher": "Выше на 50+",
  "Within 50 points": "Разница до 50",
  "50+ points lower": "Ниже на 50+",
  "Up to 30 moves": "До 30 ходов",
  "31–60 moves": "31–60 ходов",
  "Over 60 moves": "Больше 60 ходов",
};

export function labelName(label: string, t: Translate): string {
  return t(label, LABELS_RU[label] ?? label.replace(/^Moves (?=\d)/, "Ходы "));
}

/** A time control by its key, "bullet" or "Bullet". */
export function speedName(speed: string, t: Translate): string {
  return labelName(speed.charAt(0).toUpperCase() + speed.slice(1), t);
}

export function levelName(key: "twin" | "plus100" | "plus200", t: Translate): string {
  return { twin: t("Twin", "Двойник"), plus100: t("Twin +100", "Двойник +100"), plus200: t("Twin +200", "Двойник +200") }[key];
}
