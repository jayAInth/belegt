export type Piece = { text: string; quotes: string[] };

/** Where a confirmed quote stands in the page text. Quotes have single spaces, the text has line breaks. */
export function locate(text: string, quote: string): [from: number, to: number] | undefined {
  const words = quote.normalize("NFC").trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const m = new RegExp(words.join("\\s+"), "u").exec(text);
  return m ? [m.index, m.index + m[0].length] : undefined;
}

/** The page as lines, each cut where a quote begins or ends. Quotes may overlap and run over lines. */
export function markQuotes(input: string, quotes: string[]): Piece[][] {
  const text = input.normalize("NFC");
  const ranges = quotes.flatMap((quote) => {
    const at = locate(text, quote);
    return at ? [{ quote, from: at[0], to: at[1] }] : [];
  });
  let start = 0;
  return text.split("\n").map((line) => {
    const from = start;
    const to = (start += line.length + 1) - 1;
    const cuts = [...new Set([from, to, ...ranges.flatMap((r) => [r.from, r.to]).filter((c) => c > from && c < to)])].sort((a, b) => a - b);
    return cuts.slice(1).map((end, i) => ({
      text: text.slice(cuts[i], end),
      quotes: ranges.filter((r) => r.from <= cuts[i]! && r.to >= end).map((r) => r.quote),
    }));
  });
}
