import { displayEms } from "@/lib/displayWidth";

/** A word with its faded reflection underneath: you and your twin. It's as big as fits on one line, up to `maxRem`. */
export function Mirror({ text, maxRem }: { text: string; maxRem: number }) {
  return (
    <div className="@container">
      <div
        className="font-display font-extrabold leading-[0.95] tracking-tight whitespace-nowrap"
        style={{ fontSize: `min(${maxRem}rem, ${(97 / displayEms(text)).toFixed(2)}cqw)` }}
      >
        <h1>{text}</h1>
        <div aria-hidden="true" className="reflection -mt-[0.08em] text-ink">
          {text}
        </div>
      </div>
    </div>
  );
}
