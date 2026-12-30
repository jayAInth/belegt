/**
 * Records the prepared questions with a running server, through the same requests as the app:
 *   BASE_URL=http://localhost:4941 node scripts/record-examples.ts [id ...]
 * Each file keeps the date, the model and the untouched draft. MODEL_NAME sets the label when the endpoint
 * knows the model under a short name.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { advance, type Job, type Post } from "../src/lib/desk/run.ts";

type Question = { id: string; question: string; links: string[] };
const folder = new URL("../src/examples/", import.meta.url);
const base = process.env.BASE_URL ?? "http://localhost:3000";
const wanted = process.argv.slice(2);
const questions = JSON.parse(readFileSync(new URL("questions.json", folder), "utf-8")) as Question[];

const post: Post = async (path, body) => {
  const res = await fetch(`${base}/api/run/${path}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const last = JSON.parse((await res.text()).trim().split("\n").at(-1)!);
  if (last.type !== "result") throw new Error(`${path}: ${last.code} ${last.message}`);
  return last.data;
};

for (const { id, question, links } of questions) {
  if (wanted.length && !wanted.includes(id)) continue;
  let steps = 0;
  let retries = 0;
  const job: Job = { question, dropped: [], sheets: links.map((url, i) => ({ slot: (["S1", "S2", "S3"] as const)[i]!, url })) };
  const done = await advance(job, {
    post: (path, body) => (steps++, post(path, body)),
    update: () => {},
    // The file says how often a step needed its second try.
    worthAgain: (e) => (retries++, console.log("  second try after", String(e)), true),
    sleep: (ms) => new Promise((r) => setTimeout(r, ms)),
  });
  if (!done.report || done.empty) throw new Error(`${id}: no report (${done.empty ?? done.sheets.map((s) => s.failed).join()})`);
  const quotes = done.sheets.reduce((n, s) => n + (s.found?.items.length ?? 0), 0);
  const rejected = done.sheets.reduce((n, s) => n + (s.found?.rejected ?? 0), 0);
  const example = { id, saved_at: new Date().toISOString(), requests: steps, retries, quotes, rejected, report: { ...done.report, model: process.env.MODEL_NAME ?? done.report.model } };
  writeFileSync(new URL(`${id}.json`, folder), `${JSON.stringify(example, null, 1)}\n`);
  console.log(id, `${steps} requests, ${quotes} quotes, ${rejected} rejected, ${done.report.removed.length} sentences removed`);
}
