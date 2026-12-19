/**
 * Formulas inside right-to-left sentences ("n = 300", "p < .001", "F(2, 297) = 3.10", "[11.93, 12.47]")
 * must keep their left-to-right order, or Arabic text shows "300 = n". The engine's text stays plain;
 * the UI marks these runs so they can be wrapped in a left-to-right span.
 */
const FORMULA = new RegExp(
  [
    // symbol (Latin or Greek, with subscripts/superscripts), optional (arguments), comparison, number
    String.raw`[A-Za-z\u0370-\u03FF][\w\u00B2\u00B3\u2080-\u2089\u0370-\u03FF']*(?:\([^()]*\))?\s*[=<>≈≤≥]\s*[-−]?\d*\.?\d+(?:[.,]\d+)*%?`,
    // an interval such as [11.93, 12.47]
    String.raw`\[[-−]?\d[\d.,\s−-]*\]`,
  ].join("|"),
  "gu",
);

export interface Run {
  text: string;
  ltr: boolean;
}

export function formulaRuns(text: string): Run[] {
  const runs: Run[] = [];
  let last = 0;
  for (const m of text.matchAll(FORMULA)) {
    const at = m.index ?? 0;
    if (at > last) runs.push({ text: text.slice(last, at), ltr: false });
    runs.push({ text: m[0], ltr: true });
    last = at + m[0].length;
  }
  if (last < text.length) runs.push({ text: text.slice(last), ltr: false });
  return runs;
}
