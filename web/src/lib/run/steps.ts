import "server-only";
import { createHash, randomUUID } from "node:crypto";
import rules from "@shared/rules.json";
import { z } from "zod";
import { LiveError } from "../live/errors";
import { askJson, modelFor } from "../live/llm";
import { takeStep } from "../live/quota";
import { open, seal } from "../live/sign";
import { select } from "../report/passages";
import { problemsOf, quoteFinder, surroundings, years } from "../report/quotes";
import type { Report, Sentence } from "../types";
import { cleanText } from "../web/html";
import { checkUrl } from "../web/netguard";
import { LIMITS, PauseNeeded, readPage } from "../web/page";
import { FetchProblem, type Reason } from "../web/problem";
import { defuse, prompt, sourceBlock } from "./prompts";

/**
 * The steps of one report, each a short request. The browser carries the state between them. What the
 * server must be able to trust is sealed: the question, a page's hash, the quotes that were found on it.
 * So a browser cannot swap the question, bring its own quotes or use a step as a free writing service.
 */

/** Requests per run and kind. Enough for three pages, a few second tries and one repair. */
const MAX_STEPS = { read: 14, extract: 6, write: 3, repair: 2 };
/** The host stops a request after 60 seconds. */
const MODEL_MS = 50_000;
/** Generous, because some models think before they answer. A cut-off answer is lost and must be asked for again. */
const MAX_TOKENS = 8_000;

type Run = { id: string; question: string };
export type PageInfo = { slot: string; url: string; title: string; publisher: string; fetched_at: string; origin: "web" | "pasted" };
type SealedPage = PageInfo & { run: string; hash: string; years: string[] };
type Finding = { claim: string; quote: string };
type SealedEvidence = { run: string; page: PageInfo; years: string[]; items: (Finding & { context: string })[] };
type Evidence = Finding & { source: string; context: string };
type SealedDraft = { run: string; report: Report; evidence: Record<string, Evidence>; years: Record<string, string[]> };
type Section = Report["sections"][number];

/** Messages are codes here; the interface has the words for them in both languages. */
const refuse = (code: string, field?: string) => new LiveError("bad_input", code, field);

function unseal<T>(kind: string, token: string): T {
  try {
    return open<T>(kind, token);
  } catch (e) {
    if (e instanceof LiveError && e.code === "bad_input") throw refuse("run_expired");
    throw e;
  }
}

async function openRun(token: string, kind: keyof typeof MAX_STEPS): Promise<Run> {
  const run = unseal<Run>("run", token);
  if (!(await takeStep(`${run.id}#${kind}`, MAX_STEPS[kind]))) throw refuse("run_used_up");
  return run;
}

function ours<T extends { run: string }>(run: Run, kind: string, token: string): T {
  const data = unseal<T>(kind, token);
  if (data.run !== run.id) throw new LiveError("forbidden");
  return data;
}

// Input ----------------------------------------------------------------------

export const StartInput = z.strictObject({
  question: z.string().trim().min(10, "question_short").max(300, "question_long"),
});
const token = z.string().max(400_000);
const slot = z.enum(["S1", "S2", "S3"]);
const url = z.string().trim().min(1, "bad_url").max(2_000, "bad_url");
export const StepInput = z.discriminatedUnion("action", [
  z.strictObject({ action: z.literal("read"), run: token, slot, url, ticket: token.optional() }),
  z.strictObject({ action: z.literal("paste"), run: token, slot, url, text: z.string().max(60_000, "paste_long") }),
  z.strictObject({ action: z.literal("extract"), run: token, page: token, text: z.string().max(LIMITS.chars + 1_000) }),
  z.strictObject({ action: z.literal("write"), run: token, evidence: z.array(token).min(1).max(3) }),
  z.strictObject({ action: z.literal("repair"), run: token, draft: token }),
]);

// Steps ----------------------------------------------------------------------

export type ReadResult =
  | { status: "ok"; page: PageInfo; token: string; text: string }
  | { status: "wait"; seconds: number; ticket: string }
  | { status: "failed"; reason: Reason };
export type ExtractResult = { items: Finding[]; rejected: number; token: string };
/** `enough`: are there enough checked facts for a report at all? */
export type WriteResult = { report: Report; enough: boolean; repair?: string };

export function start({ question }: z.infer<typeof StartInput>) {
  return { run: seal("run", { id: randomUUID(), question } satisfies Run) };
}

export async function step(input: z.infer<typeof StepInput>, signal: AbortSignal) {
  switch (input.action) {
    case "read":
      return read(input, signal);
    case "paste":
      return paste(input);
    case "extract":
      return extract(input, signal);
    case "write":
      return write(input, signal);
    case "repair":
      return repair(input, signal);
  }
}

type Input<A> = Extract<z.infer<typeof StepInput>, { action: A }>;
type Ticket = { run: string; slot: string; url: string; from: number };

async function read(input: Input<"read">, signal: AbortSignal): Promise<ReadResult> {
  const run = await openRun(input.run, "read");
  const ticket = input.ticket ? ours<Ticket>(run, "ticket", input.ticket) : undefined;
  if (ticket && (ticket.slot !== input.slot || Date.now() < ticket.from)) throw new LiveError("forbidden");
  try {
    const page = await readPage(ticket?.url ?? input.url, signal, undefined, undefined, Boolean(ticket));
    return sealPage(run, { slot: input.slot, url: page.url, title: page.title, publisher: page.publisher, origin: "web" }, page.text);
  } catch (e) {
    if (e instanceof PauseNeeded) {
      const next: Ticket = { run: run.id, slot: input.slot, url: e.url, from: Date.now() + e.seconds * 1000 };
      return { status: "wait", seconds: e.seconds, ticket: seal("ticket", next) };
    }
    if (e instanceof FetchProblem) return { status: "failed", reason: e.reason };
    throw e;
  }
}

async function paste(input: Input<"paste">): Promise<ReadResult> {
  const run = await openRun(input.run, "read");
  const text = cleanText(input.text);
  if (text.length < LIMITS.minChars) throw refuse("paste_short", "text");
  let link: URL;
  try {
    link = checkUrl(input.url);
  } catch {
    throw refuse("bad_url", "url");
  }
  return sealPage(run, { slot: input.slot, url: link.href, title: link.hostname + link.pathname, publisher: link.hostname, origin: "pasted" }, text);
}

function sealPage(run: Run, info: Omit<PageInfo, "fetched_at">, text: string): ReadResult {
  const page: PageInfo = { ...info, fetched_at: new Date().toISOString() };
  const sealed: SealedPage = { ...page, run: run.id, hash: hash(text), years: years(text) };
  return { status: "ok", page, token: seal("page", sealed), text };
}
const hash = (text: string) => createHash("sha256").update(text).digest("base64url");

const Findings = z.strictObject({
  findings: z.array(
    z.strictObject({
      claim: z.string().describe("Eine Aussage auf Deutsch"),
      quote: z.string().describe("Wörtliche, zusammenhängende Textstelle aus der Quelle"),
    }),
  ),
});

async function extract(input: Input<"extract">, signal: AbortSignal): Promise<ExtractResult> {
  const run = await openRun(input.run, "extract");
  const page = ours<SealedPage>(run, "page", input.page);
  if (hash(input.text) !== page.hash) throw new LiveError("forbidden");
  const part = select(run.question, input.text, rules.extract_chars);
  const { data } = await ask("page_extract", { question: defuse(run.question), sources: sourceBlock(page.slot, page.title, page.url, part) }, Findings, signal);
  const find = quoteFinder(input.text);
  const items = new Map<string, SealedEvidence["items"][number]>();
  for (const f of data.findings.slice(0, 12)) {
    const quote = find(f.quote);
    if (quote) items.set(quote, { claim: f.claim.slice(0, 500), quote, context: surroundings(quote, input.text, 250, 120) });
  }
  const { slot, url, title, publisher, fetched_at, origin } = page;
  const info: PageInfo = { slot, url, title, publisher, fetched_at, origin };
  const list = [...items.values()];
  return {
    items: list.map(({ claim, quote }) => ({ claim, quote })),
    rejected: data.findings.length - list.length,
    token: seal("evidence", { run: run.id, page: info, years: page.years, items: list } satisfies SealedEvidence),
  };
}

const kind = z.enum(["fact", "assessment"]);
const evidenceIds = z.array(z.string()).describe("Nur die IDs der Belege, z. B. E3");
const Draft = z.strictObject({
  title: z.string(),
  sections: z.array(z.strictObject({ heading: z.string(), sentences: z.array(z.strictObject({ kind, text: z.string(), evidence: evidenceIds })) })),
});
const Revision = z.strictObject({
  replacements: z.array(
    z.strictObject({ id: z.string(), kind, text: z.string().describe("Neuer Satz, oder leer, wenn der Satz entfallen soll"), evidence: evidenceIds }),
  ),
});

async function write(input: Input<"write">, signal: AbortSignal): Promise<WriteResult> {
  const run = await openRun(input.run, "write");
  const found = input.evidence.map((t) => ours<SealedEvidence>(run, "evidence", t));
  if (new Set(found.map((f) => f.page.slot)).size !== found.length) throw new LiveError("forbidden");
  const evidence: Record<string, Evidence> = {};
  let n = 0;
  for (const f of found) for (const item of f.items) evidence[`E${++n}`] = { ...item, source: f.page.slot };
  if (n === 0) throw refuse("no_evidence");

  const { data } = await ask("page_write", { today: today(), question: defuse(run.question), evidence: lines(evidence, found) }, Draft, signal);
  const pageYears = Object.fromEntries(found.map((f) => [f.page.slot, f.years]));
  let id = 0;
  const sections = data.sections.slice(0, 6).map((s) => ({
    heading: s.heading.slice(0, 200),
    sentences: s.sentences.slice(0, 12).map((x) => checked(cite(`A${++id}`, x, evidence), pageYears)),
  }));
  const report: Report = {
    question: run.question,
    title: data.title.slice(0, 200),
    model: modelFor() ?? "",
    created_at: new Date().toISOString(),
    sections,
    sources: found.map(({ page: { slot: id, ...page } }) => ({ id, ...page })),
    removed: [],
    approval: null,
  };
  const failed = sections.some((s) => s.sentences.some((x) => x.problems.length));
  return {
    ...settle(report),
    ...(failed && { repair: seal("draft", { run: run.id, report, evidence, years: pageYears } satisfies SealedDraft) }),
  };
}

async function repair(input: Input<"repair">, signal: AbortSignal): Promise<WriteResult> {
  const run = await openRun(input.run, "repair");
  const { report, evidence, years: pageYears } = ours<SealedDraft>(run, "draft", input.draft);
  const failed = report.sections.flatMap((s) => s.sentences).filter((s) => s.problems.length);
  const values = {
    today: today(),
    question: defuse(run.question),
    failed: failed.map((s) => `${s.id}: ${defuse(s.text)} (Grund: ${s.problems.join("; ")})`).join("\n"),
    evidence: lines(evidence),
  };
  const { data } = await ask("page_revise", values, Revision, signal);
  const wanted = new Set(failed.map((s) => s.id));
  const fresh = new Map(
    data.replacements.filter((r) => wanted.has(r.id) && r.text.trim()).map((r) => [r.id, checked(cite(r.id, r, evidence), pageYears)]),
  );
  const sections = report.sections.map((s) => ({ ...s, sentences: s.sentences.map((x) => fresh.get(x.id) ?? x) }));
  return settle({ ...report, sections });
}

// Parts ----------------------------------------------------------------------

/** Without the date, a model takes everything after its training for a forecast. */
const today = () => new Date().toLocaleDateString("de-DE", { dateStyle: "long", timeZone: "Europe/Berlin" });

async function ask<S extends z.ZodType>(name: Parameters<typeof prompt>[0], values: Record<string, string>, schema: S, signal: AbortSignal) {
  const jsonSchema: Record<string, unknown> = z.toJSONSchema(schema);
  delete jsonSchema.$schema;
  return askJson({ ...prompt(name, values), schema, jsonSchema, maxTokens: MAX_TOKENS, timeoutMs: MODEL_MS, signal });
}

function lines(evidence: Record<string, Evidence>, found: SealedEvidence[] = []): string {
  const titles = found.map((f) => `${f.page.slot} = ${defuse(f.page.title)}`);
  const items = Object.entries(evidence).map(
    ([id, e]) => `${id} [${e.source}] ${defuse(e.claim)} | Zitat: "${defuse(e.quote)}" | Kontext: ${defuse(e.context)}`,
  );
  return [...titles, ...items].join("\n");
}

/** Turns evidence IDs into citations. The writer never supplies quotes or links. */
function cite(id: string, s: { kind: "fact" | "assessment"; text: string; evidence: string[] }, evidence: Record<string, Evidence>): Sentence {
  // Models sometimes return 'E3: "the quote"' although only the ID is asked for.
  const ids = new Set(s.evidence.flatMap((e) => /^[[ ]*(E\d+)/.exec(e)?.[1] ?? []));
  const citations = [...ids].flatMap((e) => (evidence[e] ? [{ source: evidence[e].source, quote: evidence[e].quote, found: true }] : []));
  // Nor do they always keep the IDs out of the text.
  return { id, kind: s.kind, text: s.text.replace(/\s*[[(]E\d+(?:, ?E\d+)*[\])]/g, "").trim().slice(0, 1_000), citations, problems: [] };
}

const checked = (s: Sentence, pageYears: Record<string, string[]>): Sentence => ({ ...s, problems: problemsOf(s, pageYears) });

/** Takes out what failed a check. What is left may go to the person who decides. */
function settle(report: Report): WriteResult {
  const all = report.sections.flatMap((s) => s.sentences);
  const sections: Section[] = report.sections
    .map((s) => ({ ...s, sentences: s.sentences.filter((x) => x.text && !x.problems.length) }))
    .filter((s) => s.sentences.length);
  const facts = sections.flatMap((s) => s.sentences).filter((s) => s.kind === "fact").length;
  return { report: { ...report, sections, removed: all.filter((x) => x.problems.length) }, enough: facts >= rules.min_verified_facts };
}
