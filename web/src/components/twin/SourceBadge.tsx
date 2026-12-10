/** Where a twin move came from: your own games (blue) or Maia-2 (grey). The text says it too. */
export function SourceBadge({ source, detail }: { source: "book" | "maia"; detail?: string }) {
  return source === "book" ? (
    <span title={detail} className="inline-block rounded-full bg-win px-2 py-0.5 text-[0.7rem] leading-none font-semibold whitespace-nowrap text-paper">
      from your games
    </span>
  ) : (
    <span title={detail} className="inline-block rounded-full bg-draw/45 px-2 py-0.5 text-[0.7rem] leading-none font-semibold whitespace-nowrap text-ink">
      Maia
    </span>
  );
}
