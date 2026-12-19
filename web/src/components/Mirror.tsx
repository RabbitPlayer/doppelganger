import { displayEms } from "@/lib/displayWidth";

/** --mirror-scale: the headings font of a theme may be narrower than Unbounded (see themes.css).
 *  A word with its faded reflection underneath: you and your twin. It's as big as fits on one line, up to `maxRem`. */
export function Mirror({ text, maxRem }: { text: string; maxRem: number }) {
  return (
    <div className="@container">
      <div
        className="font-display font-extrabold leading-[0.95] tracking-[var(--heading-spacing,-0.025em)] whitespace-nowrap"
        style={{ fontSize: `calc(min(${maxRem}rem, ${(97 / displayEms(text)).toFixed(2)}cqw) * var(--mirror-scale, 1))` }}
      >
        <h1 className="relative z-10">{text}</h1>
        <div aria-hidden="true" className="reflection mt-[var(--reflection-gap,-0.08em)]">
          {text}
        </div>
      </div>
    </div>
  );
}
