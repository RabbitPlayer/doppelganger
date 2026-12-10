"use client";

import { useState } from "react";

/** Copies a link to this site (the given path, or the current page) so people can paste their report anywhere. */
export function CopyLinkButton({ path }: { path?: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    const url = path ? new URL(path, window.location.origin).href : window.location.href;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      window.prompt("Copy this link:", url);
    }
  }

  return (
    <button
      type="button"
      onClick={copy}
      className="rounded-lg border-2 border-ink px-5 py-3 font-semibold hover:bg-ink hover:text-paper"
    >
      <span aria-live="polite">{copied ? "Link copied" : "Copy link"}</span>
    </button>
  );
}
