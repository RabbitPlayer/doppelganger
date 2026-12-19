"use client";

import { useState } from "react";

import { withLang } from "@/lib/i18n";

import { useLang, useT } from "./Language";

/** Copies a link to this site, marked ?lang=ru on the Russian site so chat apps show a Russian preview (the given path, or the current page) so people can paste their report anywhere. */
export function CopyLinkButton({ path }: { path?: string }) {
  const [copied, setCopied] = useState(false);
  const lang = useLang();
  const t = useT();

  async function copy() {
    const url = withLang(path ? new URL(path, window.location.origin).href : window.location.href, lang);
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      window.prompt(t("Copy this link:", "Скопируй эту ссылку:"), url);
    }
  }

  return (
    <button
      type="button"
      onClick={copy}
      className="rounded-lg border-2 border-ink px-5 py-3 font-semibold hover:bg-action hover:text-on-action"
    >
      <span aria-live="polite">{copied ? t("Link copied", "Ссылка скопирована") : t("Copy link", "Скопировать ссылку")}</span>
    </button>
  );
}
