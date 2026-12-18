// How wide each character is in the heading font (Unbounded ExtraBold), as a share of the font size.
// Measured from the font file; used to pick a size at which a username fits on one line.
const WIDTHS: Record<string, number> = {};
const GROUPS: [number, string][] = [
  [0.33, "ijl"], [0.36, "I"], [0.38, "-"], [0.48, "_"], [0.54, "1"], [0.57, "r"], [0.61, "f"], [0.62, "t"],
  [0.71, "z"], [0.74, "ex"], [0.77, "Lcks7"], [0.79, "Fhuv"], [0.82, "EoyJnPZbgpq5"], [0.85, "Tad23"],
  [0.88, "RS69KU4"], [0.91, "BX8"], [0.95, "CDY0HV"], [0.98, "GOQAN"], [1.15, "w"], [1.25, "mM"], [1.38, "W"],
];
for (const [width, characters] of GROUPS) for (const ch of characters) WIDTHS[ch] = width;

/** The width of a name in the heading font, in ems (multiples of the font size). */
export function displayEms(text: string): number {
  return [...text].reduce((sum, ch) => sum + (WIDTHS[ch] ?? 1), 0);
}
