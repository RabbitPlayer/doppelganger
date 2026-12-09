/** A word with its faded reflection underneath: you and your twin. */
export function Mirror({ text, className = "" }: { text: string; className?: string }) {
  return (
    <div className={`font-display font-extrabold leading-[0.85] tracking-tight break-all ${className}`}>
      <h1>{text}</h1>
      <div aria-hidden="true" className="reflection -mt-[0.08em] text-ink">
        {text}
      </div>
    </div>
  );
}
