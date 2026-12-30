/** The parts of the notebook that decide what is shown. */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { itemsOf, jobOf, quotesOf } from "@/lib/desk/items";
import { parseLinks, shortPath } from "@/lib/desk/links";
import { checksOf, verdictOf } from "@/lib/report/checks";
import { locate, markQuotes } from "@/lib/report/locate";
import type { Example, Report, Sentence } from "@/lib/types";

const fact = (text: string, quote: string, more: Partial<Sentence> = {}): Sentence => ({ id: text, kind: "fact", text, citations: [{ source: "S1", quote, found: true }], problems: [], ...more });

describe("parseLinks", () => {
  it("takes several links and completes them", () => {
    expect(parseLinks(" www.a.de/x\nhttps://b.de/y ", [])).toEqual({ links: ["https://www.a.de/x", "https://b.de/y"] });
  });
  it.each([
    ["", "no_link"],
    ["kein link", "bad_url"],
    ["javascript:alert(1)", "bad_url"],
    ["ftp://a.de", "bad_url"],
    ["https://a.de https://a.de", "same_link"],
    ["https://old.de", "same_link"],
  ])("refuses %j with %s", (input, code) => {
    expect(parseLinks(input, ["https://old.de"])).toEqual({ code });
  });
  it("stops at ten sources", () => {
    const nine = Array.from({ length: 9 }, (_, i) => `https://a.de/${i}`);
    expect(parseLinks("https://b.de/1", nine)).toHaveProperty("links");
    expect(parseLinks("https://b.de/1 https://b.de/2", nine)).toEqual({ code: "too_many" });
  });
  it("names a page by the end of its address", () => {
    expect(shortPath("https://a.de/presse/neuer-bericht.html")).toBe("neuer bericht");
    expect(shortPath("https://www.a.de/")).toBe("a.de");
    expect(shortPath("https://a.de/%E0%A4%A")).toBe("https://a.de/%E0%A4%A");
  });
});

describe("verdictOf", () => {
  it("is supported when all numbers are in the quote", () => {
    expect(verdictOf(fact("37 % nutzen KI.", "Es sind 37 %."))).toBe("supported");
  });
  it("is partly when the year comes from elsewhere on the page", () => {
    expect(verdictOf(fact("2026 nutzen 37 % KI.", "Es sind 37 %."))).toBe("partly");
  });
  it("never calls a conclusion or a failed sentence supported", () => {
    expect(verdictOf(fact("Das wächst.", "x", { kind: "assessment" }))).toBe("assessment");
    expect(verdictOf(fact("37 %", "37 %", { problems: ["no citation"] }))).toBe("failed");
    expect(verdictOf(fact("Ohne Zitat", "", { citations: [] }))).toBe("failed");
    expect(verdictOf(fact("37 %", "37 %", { citations: [{ source: "S1", quote: "37 %", found: false }] }))).toBe("failed");
  });
  it("lists removed sentences under failed", () => {
    const report = { sections: [{ heading: "", sentences: [fact("a", "a")] }], removed: [fact("b", "b", { problems: ["number 9 is not in the cited quote"] })] } as unknown as Report;
    const groups = checksOf(report);
    expect([groups.supported.length, groups.failed.length]).toEqual([1, 1]);
  });
});

describe("marking quotes in a page", () => {
  const page = "Titel\nIm Jahr 2026 nutzten\n37 % (KI) davon.\nEnde";
  it("finds a quote across line breaks and takes signs literally", () => {
    const [from, to] = locate(page, "nutzten 37 % (KI)")!;
    expect(page.slice(from, to)).toBe("nutzten\n37 % (KI)");
    expect(locate(page, "gibt es nicht")).toBeUndefined();
  });
  it("cuts overlapping quotes without losing text", () => {
    const lines = markQuotes(page, ["2026 nutzten 37 %", "37 % (KI)"]);
    expect(lines.map((l) => l.map((p) => p.text).join(""))).toEqual(page.split("\n"));
    expect(lines[2]!.map((p) => [p.text, p.quotes.length])).toEqual([["37 %", 2], [" (KI)", 1], [" davon.", 0]]);
  });
});

describe("the source list", () => {
  it("joins what was added with what the report used", () => {
    const job = { question: "", dropped: [], sheets: [{ slot: "S1", url: "https://a.de/1", failed: "login" as const }] };
    const items = itemsOf([{ url: "https://a.de/1", on: false }, { url: "https://b.de/2", on: true, text: "t" }], job);
    expect(items.map((i) => [i.url, i.on, i.pasted, i.sheet?.failed])).toEqual([["https://a.de/1", false, false, "login"], ["https://b.de/2", true, true, undefined]]);
  });
  it.each(["glasfaser", "e-rechnung", "nis-2", "ki-nutzung"])("opens every quote of the saved report %s", (id) => {
    const { report } = JSON.parse(readFileSync(new URL(`../src/examples/${id}.json`, import.meta.url), "utf-8")) as Example;
    const job = jobOf(report);
    for (const c of report.sections.flatMap((s) => s.sentences).flatMap((s) => s.citations)) expect(quotesOf(job.sheets.find((s) => s.slot === c.source))).toContain(c.quote);
  });
});
