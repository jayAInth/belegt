import type { Report } from "../types";
import { host, shortPath } from "./links";
import type { Job, Sheet } from "./run";
import type { Entry } from "./store";

/** One row of the source list: what the visitor added, together with what the open report made of it. */
export type Item = { url: string; site: string; title: string; pasted: boolean; on: boolean; listed: boolean; sheet?: Sheet };

export function itemsOf(entries: Entry[], job?: Job): Item[] {
  const item = (url: string, entry?: Entry, sheet?: Sheet): Item => {
    const pasted = Boolean(entry?.text || sheet?.given || sheet?.page?.origin === "pasted");
    const site = pasted ? host(url) : sheet?.page?.publisher || host(url);
    return { url, site, title: (!pasted && sheet?.page?.title) || shortPath(url), pasted, on: Boolean(entry?.on), listed: Boolean(entry), sheet };
  };
  const sheets = job?.sheets ?? [];
  const used = sheets.map((s) => item(s.url, entries.find((e) => e.url === s.url), s));
  return [...used, ...entries.filter((e) => !sheets.some((s) => s.url === e.url)).map((e) => item(e.url, e))];
}

export const quotesOf = (sheet?: Sheet) => sheet?.found?.items.map((q) => q.quote) ?? [];

/** A saved report in the shape of a finished run. Only the quotes were saved, not the page texts. */
export function jobOf(report: Report): Job {
  const all = [...report.sections.flatMap((s) => s.sentences), ...report.removed].flatMap((s) => s.citations);
  return {
    question: report.question,
    report,
    dropped: [],
    sheets: report.sources.map(({ id, ...page }) => {
      const quotes = [...new Set(all.filter((c) => c.source === id && c.found).map((c) => c.quote))];
      return { slot: id, url: page.url, page: { slot: id, origin: "web", ...page }, found: { items: quotes.map((quote) => ({ claim: "", quote })), rejected: 0, token: "" } };
    }),
  };
}
