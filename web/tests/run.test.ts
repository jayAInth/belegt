/** The order of the steps in the browser, without a server. */
import { expect, test } from "vitest";
import { advance, type Activity, type Job, type Post } from "@/lib/desk/run";

const job = (...links: string[]): Job => ({ question: "Eine lange Frage?", dropped: [], sheets: links.map((url, i) => ({ slot: (["S1", "S2", "S3"] as const)[i]!, url })) });
const report = { title: "T", sections: [], sources: [], removed: [] };

function desk(answers: Record<string, unknown> = {}) {
  let clock = 0;
  const calls: string[] = [];
  const seen: Activity[] = [];
  let last: Job | undefined;
  const post: Post = async (path, body) => {
    const b = body as { action?: string; slot?: string; url?: string; ticket?: string; page?: string };
    const name = path === "start" ? "start" : [b.action, b.slot ?? b.page, b.ticket && "ticket"].filter(Boolean).join(" ");
    calls.push(`${clock / 1000}: ${name}`);
    const given = answers[name];
    if (given instanceof Error) {
      delete answers[name];
      throw given;
    }
    if (given) return given as never;
    if (path === "start") return { run: "r" } as never;
    if (b.action === "read" || b.action === "paste") return { status: "ok", page: { slot: b.slot, url: b.url }, token: b.slot, text: "x" } as never;
    if (b.action === "extract") return { items: [{ claim: "c", quote: "q" }], rejected: 0, token: "e" } as never;
    return { report, enough: true } as never;
  };
  const go = (j: Job, again = false) => advance(j, { post, worthAgain: () => again, now: () => clock, sleep: async (ms) => void (clock += ms), update: (next, a) => ((last = next), seen.push(a)) });
  return { calls, seen, go, last: () => last! };
}

test("reads, looks for quotes, writes", async () => {
  const d = desk();
  const done = await d.go(job("https://a.example/1", "https://b.example/2"));
  expect(d.calls).toEqual(["0: start", "0: read S1", "0: read S2", "0: extract S1", "0: extract S2", "0: write"]);
  expect(done.report).toBeDefined();
  // The texts stay for showing quotes in place. Nothing that could continue the run stays.
  expect(done.sheets.map((s) => [s.text, s.token, s.found?.token])).toEqual([["x", undefined, ""], ["x", undefined, ""]]);
  expect(done.run).toBeUndefined();
});

test("a pause of one site is used for other work and never cut short", async () => {
  const wait = { status: "wait", seconds: 30, ticket: "t" };
  const d = desk({ "read S1": wait, "read S3": wait });
  await d.go(job("https://a.example/1", "https://b.example/2", "https://a.example/3"));
  expect(d.calls).toEqual([
    "0: start", "0: read S1", "0: read S2", "0: extract S2",
    "30.25: read S1 ticket", "30.25: read S3", "30.25: extract S1",
    "60.5: read S3 ticket", "60.5: extract S3", "60.5: write",
  ]);
});

test("an unreadable page waits for a decision, and nothing is written before it", async () => {
  const d = desk({ "read S2": { status: "failed", reason: "login" } });
  const half = await d.go(job("https://a.example/1", "https://b.example/2"));
  expect(d.calls.at(-1)).toBe("0: extract S1");
  expect(half.report).toBeUndefined();
  half.sheets[1]!.skipped = true;
  expect((await d.go(half)).report).toBeDefined();
  expect(d.calls.at(-1)).toBe("0: write");
});

test("a failed step is repeated alone", async () => {
  const d = desk({ write: new Error("model_failed") });
  await expect(d.go(job("https://a.example/1"))).rejects.toThrow("model_failed");
  const before = d.calls.length;
  await d.go(d.last());
  expect(d.calls.slice(before)).toEqual(["0: write"]);
});

test("a slow model step gets one second try without asking", async () => {
  const d = desk({ write: new Error("timeout") });
  const done = await d.go(job("https://a.example/1"), true);
  expect(done.report).toBeDefined();
  expect(d.calls.slice(-2)).toEqual(["0: write", "0: write"]);
  expect(d.seen.filter((a) => "again" in a)).not.toHaveLength(0);
});

test("one repair, then the result as it is", async () => {
  const d = desk({ write: { report, enough: false, repair: "draft" } });
  const done = await d.go(job("https://a.example/1"));
  expect(d.calls.slice(-2)).toEqual(["0: write", "0: repair"]);
  expect(done.empty).toBeUndefined();
});

test("no quotes at all ends without a report", async () => {
  const d = desk({ "extract S1": { items: [], rejected: 2, token: "e" } });
  const done = await d.go(job("https://a.example/1"));
  expect(done).toMatchObject({ empty: "no_evidence" });
  expect(d.calls.at(-1)).toBe("0: extract S1");
});

test("text that was pasted before the start is used instead of opening the page", async () => {
  const d = desk();
  const start = job("https://a.example/1", "https://b.example/2");
  start.sheets[0]!.given = "Eingefügter Text";
  const done = await d.go(start);
  expect(d.calls.slice(0, 3)).toEqual(["0: start", "0: paste S1", "0: read S2"]);
  expect(done.sheets[0]).not.toHaveProperty("given", "Eingefügter Text");
});
