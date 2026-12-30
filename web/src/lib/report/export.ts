import { citationKey, numberCitations, quoteLink } from "../format";
import type { Report, Source } from "../types";

/** Downloads of a released report. The reports are German, so the files are too, whatever the interface language. */
export const PASTED = "Text vom Nutzer eingefügt, nicht online geprüft";
export const METHOD =
  "Jeder Tatsachensatz trägt mindestens ein Zitat, das im Text der genannten Seite steht, und jede Zahl steht in einem seiner Zitate. " +
  "Ob der Satz das Zitat richtig wiedergibt, hat die Person beurteilt, die den Bericht freigegeben hat. " +
  "Sätze mit dem Zusatz „Einschätzung“ sind Folgerungen einer KI.";

/** Leaves out what the reviewer took out, then sections and sources that nothing refers to any more. */
export function released(report: Report, dropped: string[], approval: Report["approval"]): Report {
  const out = new Set(dropped);
  const sections = report.sections
    .map((s) => ({ ...s, sentences: s.sentences.filter((x) => !out.has(x.id)) }))
    .filter((s) => s.sentences.length);
  const used = new Set(sections.flatMap((s) => s.sentences).flatMap((s) => s.citations.map((c) => c.source)));
  return { ...report, sections, sources: report.sources.filter((s) => used.has(s.id)), approval };
}

export type Reference = { number: number; quote: string; source: Source; href: string };

export function references(report: Report): Reference[] {
  return [...numberCitations(report)].flatMap(([key, number]) => {
    const [id, quote] = key.split("\n") as [string, string];
    const source = report.sources.find((s) => s.id === id);
    // A pasted text may differ from the page, so the link does not promise to find the quote there.
    return source ? [{ number, quote, source, href: source.origin === "pasted" ? source.url : quoteLink(source.url, quote) }] : [];
  });
}

export const day = (iso: string) => new Date(iso).toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric", timeZone: "Europe/Berlin" });
export const origin = (s: Source) => (s.origin === "pasted" ? PASTED : `abgerufen am ${day(s.fetched_at)}`);

export function facts(report: Report): string[] {
  const by = report.approval?.reviewer.trim();
  return [
    `Frage: ${report.question}`,
    `Erstellt mit KI am ${day(report.created_at)}`,
    ...(report.approval?.at ? [`Geprüft und freigegeben am ${day(report.approval.at)}${by ? ` von ${by}` : ""}`] : []),
  ];
}

const marks = (report: Report, citations: { source: string; quote: string }[]) => {
  const numbers = numberCitations(report);
  return [...new Set(citations.map((c) => numbers.get(citationKey(c))!))].sort((a, b) => a - b);
};

/** Escapes text from the model or a web page so that it cannot add markup or links. */
const md = (text: string) => text.trim().replace(/\s+/g, " ").replace(/[\\`*_{}[\]<>#|!]/g, "\\$&");

export function toMarkdown(report: Report): string {
  const out = [`# ${md(report.title)}`, "", ...facts(report).map((f) => `- ${md(f)}`), "", METHOD, ""];
  for (const section of report.sections) {
    const sentences = section.sentences.map((s) => {
      const label = s.kind === "assessment" ? "*Einschätzung:* " : "";
      return `${label}${md(s.text)}${marks(report, s.citations).map((n) => `[^${n}]`).join("")}`;
    });
    out.push(`## ${md(section.heading)}`, "", sentences.join(" "), "");
  }
  for (const r of references(report)) {
    const link = r.href.replaceAll("(", "%28").replaceAll(")", "%29");
    out.push(`[^${r.number}]: „${md(r.quote)}“ - [${md(r.source.publisher)}: ${md(r.source.title)}](${link}), ${origin(r.source)}`);
  }
  return `${out.join("\n")}\n`;
}

export function toText(report: Report): string {
  const out = [report.title, "", ...facts(report), ""];
  for (const section of report.sections) {
    const sentences = section.sentences.map((s) => {
      const label = s.kind === "assessment" ? "Einschätzung: " : "";
      return `${label}${s.text}${marks(report, s.citations).map((n) => ` [${n}]`).join("")}`;
    });
    out.push(section.heading, sentences.join(" "), "");
  }
  out.push("Belege", ...references(report).map((r) => `[${r.number}] „${r.quote}“ ${r.source.publisher}: ${r.source.title}, ${r.source.url}, ${origin(r.source)}`), "", METHOD);
  return `${out.join("\n")}\n`;
}

const e = (text: string) => text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const STYLE =
  ":root{color-scheme:light dark}body{max-width:44rem;margin:2rem auto;padding:0 1rem;font:1.05rem/1.65 Georgia,serif}" +
  "h1{line-height:1.2}h2{margin-top:2rem;font-size:1.25rem}.meta,.note,ol{font:.875rem/1.5 system-ui,sans-serif}" +
  ".assessment{font-style:italic}sup a{text-decoration:none;padding:0 .15em}li{margin:.6rem 0}";

export function toHtml(report: Report): string {
  const body = [
    `<h1>${e(report.title)}</h1>`,
    `<ul class="meta">${facts(report).map((f) => `<li>${e(f)}</li>`).join("")}</ul>`,
    `<p class="note">${e(METHOD)}</p>`,
  ];
  for (const section of report.sections) {
    const sentences = section.sentences.map((s) => {
      const text = s.kind === "assessment" ? `<span class="assessment">Einschätzung: ${e(s.text)}</span>` : e(s.text);
      return text + marks(report, s.citations).map((n) => `<sup><a href="#beleg-${n}">${n}</a></sup>`).join("");
    });
    body.push(`<h2>${e(section.heading)}</h2><p>${sentences.join(" ")}</p>`);
  }
  const list = references(report).map(
    (r) =>
      `<li id="beleg-${r.number}">„${e(r.quote)}“<br><a href="${e(r.href)}" rel="noreferrer">${e(r.source.publisher)}: ${e(r.source.title)}</a>, ${e(origin(r.source))}</li>`,
  );
  return (
    `<!doctype html>\n<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">` +
    `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">` +
    `<title>${e(report.title)}</title><style>${STYLE}</style></head><body>\n${body.join("\n")}\n<h2>Belege</h2><ol>${list.join("\n")}</ol>\n</body></html>\n`
  );
}
