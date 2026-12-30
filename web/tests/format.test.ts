import { describe, expect, it } from "vitest";
import { numberCitations, percent, quoteLink } from "@/lib/format";
import type { Report } from "@/lib/types";

describe("quoteLink", () => {
  it("escapes the dash, which separates parts of a text fragment", () => {
    expect(quoteLink("https://a.example/", "NIS-2 gilt")).toBe(
      "https://a.example/#:~:text=NIS%2D2%20gilt",
    );
  });
  it("uses start and end of long quotes", () => {
    const link = quoteLink("https://a.example/", "a b c d e f g h i j k l");
    expect(link).toBe("https://a.example/#:~:text=a%20b%20c%20d%20e,h%20i%20j%20k%20l");
  });
  it("leaves an existing fragment alone", () => {
    expect(quoteLink("https://a.example/#x", "abc")).toBe("https://a.example/#x");
  });
});

describe("percent", () => {
  it("does not divide by zero", () => {
    expect(percent(0, 0)).toBe("n/a");
    expect(percent(1, 3)).toBe("33%");
  });
});

describe("numberCitations", () => {
  it("gives one number per distinct quote in reading order", () => {
    const cite = (source: string, quote: string) => ({ source, quote, found: true });
    const sentence = (id: string, citations: ReturnType<typeof cite>[]) => ({
      id,
      kind: "fact" as const,
      text: id,
      citations,
      problems: [],
    });
    const report = {
      sections: [
        { heading: "x", sentences: [sentence("A1", [cite("S2", "b")])] },
        { heading: "y", sentences: [sentence("A2", [cite("S1", "a"), cite("S2", "b")])] },
      ],
    } as unknown as Report;
    expect([...numberCitations(report).values()]).toEqual([1, 2]);
  });
});
