import { expect, test } from "vitest";
import { released, toHtml, toMarkdown, toText } from "@/lib/report/export";
import { markNumbers } from "@/lib/report/quotes";
import type { Report } from "@/lib/types";

const cite = (source: string, quote: string) => ({ source, quote, found: true });
const draft: Report = {
  question: "Frage?",
  title: 'Titel <script>alert("x")</script>',
  model: "m",
  created_at: "2026-12-30T10:00:00Z",
  sections: [
    { heading: "Eins", sentences: [{ id: "A1", kind: "fact", text: "Es sind 37 %. [Klick](http://boese.example)", citations: [cite("S1", "37 % der *Betriebe*")], problems: [] }] },
    { heading: "Zwei", sentences: [{ id: "A2", kind: "assessment", text: "Das lohnt sich.", citations: [cite("S2", "ein Zitat")], problems: [] }] },
  ],
  sources: [
    { id: "S1", url: "https://amt.example/a(b)", title: "Seite", publisher: "Amt", fetched_at: "2026-12-30T10:00:00Z", origin: "web" },
    { id: "S2", url: "https://b.example/", title: "Andere", publisher: "B", fetched_at: "2026-12-30T10:00:00Z", origin: "pasted" },
  ],
  removed: [],
  approval: null,
};
const approval = { reviewer: "Erika", at: "2026-12-31T10:00:00Z" };

test("what the person took out is gone, with its section and source", () => {
  const r = released(draft, ["A2"], approval);
  expect(r.sections.map((s) => s.heading)).toEqual(["Eins"]);
  expect(r.sources.map((s) => s.id)).toEqual(["S1"]);
  for (const file of [toMarkdown(r), toHtml(r), toText(r)]) {
    expect(file).not.toContain("lohnt");
    expect(file).toContain("Geprüft und freigegeben am 31.12.2026 von Erika");
  }
});
test("foreign text cannot add markup or links", () => {
  const r = released(draft, [], approval);
  expect(toHtml(r)).not.toContain("<script>");
  expect(toMarkdown(r)).toContain("\\[Klick\\](http://boese.example)");
  expect(toMarkdown(r)).toContain("(https://amt.example/a%28b%29#:~:text=");
});
test("pasted text is marked and its link promises nothing", () => {
  const r = released(draft, [], approval);
  for (const file of [toMarkdown(r), toHtml(r), toText(r)]) expect(file).toContain("Text vom Nutzer eingefügt, nicht online geprüft");
  expect(toMarkdown(r)).toContain("(https://b.example/), Text vom Nutzer");
});
test("marks the numbers that were checked", () => {
  const marked = (text: string, ...only: string[]) => markNumbers(text, new Set(only)).filter((p) => p.mark).map((p) => p.text);
  expect(marked("Bis 30.09.2026 waren es 20.141 nach NIS-2.", "30", "2026", "20141", "2")).toEqual(["30.09.", "2026", "20.141"]);
  expect(marked("26 % und 37 % am 30.09.2026", "37", "30")).toEqual(["37", "30.09."]);
  expect(markNumbers("a 1 b", new Set(["1"])).map((p) => p.text).join("")).toBe("a 1 b");
});
