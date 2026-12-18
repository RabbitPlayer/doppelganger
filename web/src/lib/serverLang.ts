// The page's language for server components (from the hidden /en or /ru part of the address, see proxy.ts).

import { lang } from "next/root-params";

import { isLang, type Lang, type Translate, translator } from "./i18n";

export async function getLang(): Promise<Lang> {
  const value = await lang();
  return isLang(value) ? value : "en";
}

export async function getT(): Promise<Translate> {
  return translator(await getLang());
}
