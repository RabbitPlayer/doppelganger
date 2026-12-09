"use client";

import { useState } from "react";

/** Copies the current page address so people can paste their report anywhere. */
export function CopyLinkButton() {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      window.prompt("Copy this link:", window.location.href);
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
