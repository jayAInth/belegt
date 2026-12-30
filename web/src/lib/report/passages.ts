/**
 * Picks the parts of a page that matter for a question, without embeddings.
 * Port of `src/belegt/passages.py` for a single page. `tests/shared/passages.json` tests both.
 */
export function splitPassages(text: string, size = 700): string[] {
  const parts: string[] = [];
  let current = "";
  for (const block of text.split(/\n+/)) {
    for (const piece of block.length > size ? block.split(/(?<=[.!?]) (?=[A-ZÄÖÜ])/) : [block]) {
      if (current && current.length + piece.length > size) {
        parts.push(current);
        current = "";
      }
      current = current ? `${current}\n${piece}` : piece;
    }
  }
  return current ? [...parts, current] : parts;
}

/** Character 4-grams find German compounds that word matching misses ("Ladepunkte" in "Schnellladepunkte"). */
function grams(text: string): Set<string> {
  const out = new Set<string>();
  for (const [word] of text.toLowerCase().matchAll(/[\p{L}\p{N}_]{4,}/gu))
    for (let i = 0; i + 4 <= word.length; i++) out.add(word.slice(i, i + 4));
  return out;
}

/** Best passages within `maxChars`, in page order. The first one is kept: it carries the date and the topic. */
export function select(query: string, page: string, maxChars: number): string {
  const chunks = splitPassages(page);
  const found = chunks.map(grams);
  const frequency = new Map<string, number>();
  for (const set of found) for (const g of set) frequency.set(g, (frequency.get(g) ?? 0) + 1);
  const wanted = grams(query);
  const scores = found.map((set, i) =>
    i === 0 ? Infinity : [...wanted].reduce((sum, g) => (set.has(g) ? sum + Math.log(1 + chunks.length / frequency.get(g)!) : sum), 0),
  );
  const order = chunks.map((_, i) => i).sort((a, b) => (scores[a] === scores[b] ? a - b : scores[b]! - scores[a]!));
  const chosen: number[] = [];
  let used = 0;
  for (const i of order) {
    if (used + chunks[i]!.length > maxChars) continue;
    chosen.push(i);
    used += chunks[i]!.length;
  }
  chosen.sort((a, b) => a - b);
  return chosen.map((i, n) => (n === 0 ? "" : i === chosen[n - 1]! + 1 ? "\n" : "\n[Auslassung]\n") + chunks[i]).join("");
}
