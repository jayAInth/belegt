/** The cases in `tests/shared` also run against the Python library in `tests/test_shared.py`. */
import { describe, expect, it, test } from "vitest";
import { select } from "@/lib/report/passages";
import { missingNumbers, numbers, problemsOf, quoteFinder, years } from "@/lib/report/quotes";
import { checkUrl, isPublic } from "@/lib/web/netguard";
import addresses from "../../tests/shared/addresses.json";
import missing from "../../tests/shared/missing_numbers.json";
import numberCases from "../../tests/shared/numbers.json";
import passages from "../../tests/shared/passages.json";
import quotes from "../../tests/shared/quotes.json";
import sentences from "../../tests/shared/sentences.json";

const find = quoteFinder(quotes.page);

describe("quotes", () => {
  it.each(quotes.cases)("$why", ({ quote, found }) => expect(find(quote)).toBe(found));
});
describe("numbers", () => {
  it.each(numberCases)("$text", (c) => expect([...numbers(c.text)].sort()).toEqual(c.numbers));
});
describe("missing numbers", () => {
  it.each(missing)("$why", (c) => expect(missingNumbers(c.sentence, c.quotes, years(c.page))).toEqual(c.missing));
});
describe("sentences", () => {
  it.each(sentences)("$why", (c) => {
    const citations = c.quotes.map((q) => ({ source: "S1", quote: find(q) ?? q, found: find(q) !== null }));
    const sentence = { kind: c.kind as "fact" | "assessment", text: c.text, citations };
    expect(problemsOf(sentence, { S1: years(quotes.page) })).toEqual(c.problems);
  });
});
test("addresses", () => {
  expect(addresses.private.filter(isPublic)).toEqual([]);
  expect(addresses.public.filter((a) => !isPublic(a))).toEqual([]);
  for (const url of addresses.refused_urls) expect(() => checkUrl(url), url).toThrow();
});
test("passages", () => {
  const { head, filler, repeat, sections, needle, query, max_chars, chosen } = passages;
  const text = Array.from({ length: sections }, (_, i) => filler.replace("{i}", String(i)).repeat(repeat)).join("\n");
  expect(select(query, `${head}\n${text}\n${needle}\n${text}`, max_chars)).toBe(chosen);
});
