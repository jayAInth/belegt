import type { ExtractResult, PageInfo, ReadResult, WriteResult } from "../run/steps";
import type { Report } from "../types";
import type { Reason } from "../web/problem";

/** One source of a report and how far it is. */
export type Sheet = {
  slot: string;
  url: string;
  /** Text the visitor pasted before the start. The page itself is then not opened. */
  given?: string;
  page?: PageInfo;
  token?: string;
  text?: string;
  failed?: Reason;
  skipped?: boolean;
  pause?: { ticket: string; until: number };
  found?: ExtractResult;
};

export type Job = {
  /** Tells saved reports apart. Set by the store. */
  id?: string;
  question: string;
  run?: string;
  sheets: Sheet[];
  /** First checked draft. `repair` is there while failed sentences may still be rewritten once. */
  draft?: WriteResult;
  report?: Report;
  /** Set when there is nothing to release. */
  empty?: "no_evidence" | "too_few";
  dropped: string[];
  released?: { name: string; at: string };
};

export type Activity =
  | { kind: "start" }
  | { kind: "write" | "repair"; again?: boolean }
  | { kind: "read"; slot: string }
  | { kind: "extract"; slot: string; again?: boolean }
  | { kind: "pause"; slot: string; until: number };

export type Post = <T>(path: "start" | "step", body: unknown) => Promise<T>;
type Tools = {
  post: Post;
  /** Called after every change, so that the caller can show and save it. */
  update: (job: Job, activity: Activity) => void;
  sleep: (ms: number) => Promise<void>;
  /** Says whether a failed model step deserves a second try without asking: too slow, or an unreadable answer. */
  worthAgain?: (error: unknown) => boolean;
  now?: () => number;
};

const host = (url: string) => {
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
};

/** Pages that could not be read and still need a decision from the visitor. */
export const undecided = (job: Job) => job.sheets.filter((s) => s.failed && !s.skipped);

/**
 * Takes the next open step until the draft is done or a person must decide. Everything it needs is in
 * `job`, so stopping, a failed step and a reload all continue the same way: by calling it again.
 */
export async function advance(start: Job, { post, update, sleep, worthAgain = () => false, now = Date.now }: Tools): Promise<Job> {
  let job = start;
  let doing: Activity = { kind: "start" };
  const begin = (activity: Activity) => update(job, (doing = activity));
  const set = (change: Partial<Job>) => update((job = { ...job, ...change }), doing);
  const setSheet = (slot: string, change: Partial<Sheet>) =>
    set({ sheets: job.sheets.map((s) => (s.slot === slot ? { ...s, ...change } : s)) });

  const askModel = async <T,>(activity: Extract<Activity, { again?: boolean }>, body: object): Promise<T> => {
    begin(activity);
    try {
      return await post<T>("step", { run: job.run, ...body });
    } catch (e) {
      if (!worthAgain(e)) throw e;
      begin({ ...activity, again: true });
      return post<T>("step", { run: job.run, ...body });
    }
  };

  if (!job.run) {
    begin({ kind: "start" });
    set(await post<{ run: string }>("start", { question: job.question }));
  }
  const { run } = job;

  const read = async (sheet: Sheet, ticket?: string) => {
    begin({ kind: "read", slot: sheet.slot });
    const { slot, url, given } = sheet;
    const r = await post<ReadResult>("step", given ? { action: "paste", run, slot, url, text: given } : { action: "read", run, slot, url, ticket });
    if (r.status === "ok") setSheet(slot, { page: r.page, token: r.token, text: r.text, given: undefined, pause: undefined });
    else if (r.status === "wait") setSheet(sheet.slot, { pause: { ticket: r.ticket, until: now() + r.seconds * 1000 + 250 } });
    else setSheet(sheet.slot, { failed: r.reason, pause: undefined });
  };

  for (;;) {
    const waiting = job.sheets.filter((s) => s.pause);
    const due = waiting.find((s) => s.pause!.until <= now());
    if (due) {
      await read(due, due.pause!.ticket);
      continue;
    }
    // While one page of a site waits, a second page of the same site would break the pause it asked for.
    const next = job.sheets.find((s) => !s.page && !s.failed && !s.pause && !waiting.some((w) => host(w.url) === host(s.url)));
    if (next) {
      await read(next);
      continue;
    }
    const unread = job.sheets.find((s) => s.page && !s.found);
    if (unread) {
      const found = await askModel<ExtractResult>({ kind: "extract", slot: unread.slot }, { action: "extract", page: unread.token, text: unread.text });
      setSheet(unread.slot, { found });
      continue;
    }
    if (waiting.length) {
      const first = waiting.reduce((a, b) => (a.pause!.until < b.pause!.until ? a : b));
      begin({ kind: "pause", slot: first.slot, until: first.pause!.until });
      await sleep(Math.max(0, first.pause!.until - now()));
      continue;
    }
    break;
  }
  if (undecided(job).length) return job;

  const found = job.sheets.flatMap((s) => (s.found?.items.length ? [s.found.token] : []));
  if (!found.length) {
    set({ empty: "no_evidence" });
    return job;
  }
  if (!job.draft) {
    set({ draft: await askModel<WriteResult>({ kind: "write" }, { action: "write", evidence: found }) });
  }
  if (job.draft!.repair) {
    set({ draft: await askModel<WriteResult>({ kind: "repair" }, { action: "repair", draft: job.draft!.repair }) });
  }
  set(finish(job));
  return job;
}

/** Ends the run with the draft as it is. The texts stay, so that a quote can be shown where it stands. */
export function finish(job: Job): Partial<Job> {
  const { report, enough } = job.draft!;
  const sheets = job.sheets.map(({ slot, url, page, text, failed, skipped, found }) => ({ slot, url, page, text, failed, skipped, found: found && { ...found, token: "" } }));
  return { report, empty: enough ? undefined : "too_few", sheets, draft: undefined, run: undefined };
}
