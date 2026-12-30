import type { Lang } from "./lang";
import type { Report, Run } from "./types";

/** Link that makes browsers scroll to the quote on the source page. */
export function quoteLink(url: string, quote: string): string {
  if (url.includes("#")) return url;
  const words = quote.split(/\s+/);
  const parts =
    words.length > 10 ? [words.slice(0, 5).join(" "), words.slice(-5).join(" ")] : [quote];
  const fragment = parts.map((p) => encodeURIComponent(p).replaceAll("-", "%2D")).join(",");
  return `${url}#:~:text=${fragment}`;
}

export function percent(part: number, whole: number): string {
  return whole === 0 ? "n/a" : `${Math.round((100 * part) / whole)}%`;
}

export function count(value: number, lang: Lang): string {
  return value.toLocaleString(lang === "de" ? "de-DE" : "en-US");
}

export function date(iso: string, lang: Lang): string {
  return new Date(iso).toLocaleDateString(lang === "de" ? "de-DE" : "en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Europe/Berlin",
  });
}

export function tokens(run: Run): number {
  return run.usage.input_tokens + run.usage.output_tokens;
}

export function sentencesOf(report: Report) {
  return report.sections.flatMap((s) => s.sentences);
}

/** Number citations in reading order; the same quote keeps its number. */
export function numberCitations(report: Report): Map<string, number> {
  const numbers = new Map<string, number>();
  for (const sentence of sentencesOf(report))
    for (const c of sentence.citations) {
      const key = citationKey(c);
      if (!numbers.has(key)) numbers.set(key, numbers.size + 1);
    }
  return numbers;
}

export function citationKey(c: { source: string; quote: string }): string {
  return `${c.source}\n${c.quote}`;
}
