/**
 * Checks that need no model: is the quote on the page, are the numbers in the quote?
 * Port of `src/belegt/quotes.py`. `tests/shared/*.json` tests both.
 */
import rules from "@shared/rules.json";

const FOLD = new Map(Object.entries(rules.fold));
const L = "[\\p{L}\\p{N}_]"; // what \w means in Python; the JavaScript one knows no umlauts
const YEAR = /^(19|20)\d\d$/;

type Folded = { page: string; text: string; from: number[]; to: number[] };

/** Fold typography, case and whitespace, and remember where each character came from. */
function fold(input: string): Folded {
  const page = input.normalize("NFC");
  let text = "";
  const from: number[] = [];
  const to: number[] = [];
  let index = 0;
  for (const char of page) {
    const end = index + char.length;
    for (const piece of char.normalize("NFKC")) {
      const plain = (FOLD.get(piece) ?? piece).toLowerCase().replace("ß", "ss");
      for (const c of plain) {
        const space = /\s/u.test(c);
        if (space && (text === "" || text.endsWith(" "))) continue;
        const add = space ? " " : c;
        text += add;
        for (let i = 0; i < add.length; i++) {
          from.push(index);
          to.push(end);
        }
      }
    }
    index = end;
  }
  return { page, text, from, to };
}

/** Returns a lookup for one page, so that its text is folded only once. */
export function quoteFinder(page: string): (quote: string) => string | null {
  const hay = fold(page);
  return (quote) => {
    const needle = fold(quote).text.trim().replace(/^"+|"+$/g, "").trim();
    const length = [...needle].length;
    if (length < rules.min_quote_chars || length > rules.max_quote_chars) return null;
    const start = hay.text.indexOf(needle);
    if (start < 0) return null;
    const end = start + needle.length;
    // The match must not begin or end inside a number: "5 %" is not a quote from "15 %".
    const digit = (s: string | undefined) => s !== undefined && /\p{Nd}/u.test(s);
    if (digit(hay.text[start - 1]) && digit(needle[0])) return null;
    if (digit(hay.text[end]) && digit(needle.at(-1))) return null;
    return hay.page.slice(hay.from[start], hay.to[end - 1]).trim().split(/\s+/).join(" ");
  };
}

/** The page text around a confirmed quote: names the group, period or table column. */
export function surroundings(quote: string, page: string, before: number, after: number): string {
  const flat = page.normalize("NFC").trim().split(/\s+/).join(" ");
  const start = flat.indexOf(quote);
  return start < 0 ? quote : flat.slice(Math.max(0, start - before), start + quote.length + after);
}

const MONTHS: Record<string, number> = rules.months;
const NUMBER = /(?<![A-Za-zÄÖÜäöüß\d])(?<![A-Za-z]-)(?:\d{1,3}(?:[. ]\d{3})+(?:,\d+)?(?!\d)|\d+(?:[.,]\d+)?)/g;
const NAMED_DATE = new RegExp(`(\\d{1,2})\\. ?(${Object.keys(MONTHS).join("|")})(?!${L})`, "giu");
const NUMERIC_DATE = new RegExp(`(?<!${L})(\\d{1,2})\\.(\\d{1,2})\\.(?=(?:19|20)\\d\\d(?!${L}))`, "gu");

function canonical(raw: string): string {
  let n = /^\d{1,3}(?:[. ]\d{3})+(?:,\d+)?$/.test(raw) ? raw.replace(/[. ]/g, "") : raw;
  n = n.replace(",", ".");
  if (n.includes(".")) n = n.replace(/0+$/, "").replace(/\.$/, "");
  return n.replace(/^0+/, "") || "0";
}

/** Numbers in German notation, in one canonical form. Digits inside names (CO2, NIS-2) are skipped. */
export function numbers(input: string): Set<string> {
  const text = input
    .normalize("NFKC")
    .replace(NAMED_DATE, (_, day: string, month: string) => `${day} / ${MONTHS[month.toLowerCase()]} / `)
    .replace(NUMERIC_DATE, "$1 / $2 / ");
  return new Set([...text.matchAll(NUMBER)].map((m) => canonical(m[0])));
}

export function years(page: string): string[] {
  return [...numbers(page)].filter((n) => YEAR.test(n)).sort();
}

const WORDS = Object.entries(rules.number_words).map(
  ([word, n]) => [new RegExp(`(?<!${L})${word}(?!${L})`, "u"), n] as const,
);

/**
 * Numbers in the sentence that its evidence does not contain. Figures must be in a cited quote.
 * Years may be anywhere on the cited page, because pages usually state the year once, in the heading.
 */
export function missingNumbers(sentence: string, quotes: string[], pageYears: Iterable<string>): string[] {
  const known = new Set<string>();
  for (const quote of quotes) {
    for (const n of numbers(quote)) known.add(n);
    for (const [word, n] of WORDS) if (word.test(quote.toLowerCase())) known.add(n);
  }
  const allowed = new Set(pageYears);
  return [...numbers(sentence)].filter((n) => !known.has(n) && !(YEAR.test(n) && allowed.has(n))).sort();
}

type Checkable = { kind: "fact" | "assessment"; text: string; citations: { source: string; quote: string; found: boolean }[] };

/** All problems code can see. Same wording as in Python, so that saved and live reports read alike. */
export function problemsOf(s: Checkable, pageYears: Record<string, string[]>): string[] {
  const problems = s.citations.filter((c) => !c.found).map((c) => `quote not found on ${c.source}`);
  if (s.kind === "assessment") {
    if ([...numbers(s.text)].some((n) => !YEAR.test(n))) problems.push("assessment contains a number");
    return problems;
  }
  if (s.citations.length === 0) problems.push("no citation");
  const good = s.citations.filter((c) => c.found);
  const missing = missingNumbers(s.text, good.map((c) => c.quote), good.flatMap((c) => pageYears[c.source] ?? []));
  return [...problems, ...missing.map((n) => `number ${n} is not in the cited quote`)];
}

const DATE_OR_NUMBER = new RegExp(`(?<!${L})\\d{1,2}\\.\\d{1,2}\\.(?=\\d{4}(?!${L}))|${NUMBER.source}`, "gu");

/** Splits a text at the given numbers, so that the interface can mark them. */
export function markNumbers(text: string, only: Set<string>): { text: string; mark: boolean }[] {
  const parts: { text: string; mark: boolean }[] = [];
  let end = 0;
  for (const m of text.matchAll(DATE_OR_NUMBER)) {
    // The day and month of "30.09.2026" are one mark.
    if (!only.has(canonical(m[0].replace(/\.\d+\.$/, "")))) continue;
    parts.push({ text: text.slice(end, m.index), mark: false }, { text: m[0], mark: true });
    end = m.index + m[0].length;
  }
  return [...parts, { text: text.slice(end), mark: false }].filter((p) => p.text);
}
