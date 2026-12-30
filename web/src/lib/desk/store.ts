"use client";
import { useSyncExternalStore } from "react";
import type { Quota } from "../live/quota";
import type { Reason } from "../web/problem";
import { PER_REPORT } from "./links";
import { isKnownError } from "./messages";
import { type Activity, advance, finish, type Job, type Sheet } from "./run";

/** A source in the list. `on`: use it for the next report. `text`: pasted by the visitor. */
export type Entry = { url: string; on: boolean; text?: string };
export type Form = { question: string; sources: Entry[] };
type Live = { ready: boolean; code?: string; quota?: Quota };
type State = {
  form: Form;
  job?: Job;
  /** Earlier reports of this browser, the newest first. */
  past: Job[];
  activity?: Activity;
  /** Code of the last failed step. */
  error?: string;
  live?: Live;
};

const KEY = "belegt.notebook.1";
const KEEP = 12;
const blank: State = { form: { question: "", sources: [] }, past: [] };
let state = blank;
let loaded = false;
let running: AbortController | undefined;
let startedAt = 0;
const listeners = new Set<() => void>();

/** The desk lives outside the components: a run goes on while the visitor looks at another page of the app. */
export function useDesk(): State {
  return useSyncExternalStore(subscribe, () => state, () => blank);
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (!loaded) {
    loaded = true;
    load();
    void refreshLive();
  }
  return () => void listeners.delete(listener);
}

function set(change: Partial<State>) {
  state = { ...state, ...change };
  if ("job" in change || "form" in change || "past" in change) save();
  listeners.forEach((l) => l());
}

function save() {
  const { form, job, past } = state;
  const light = past.map((j) => ({ ...j, sheets: j.sheets.map((s) => ({ ...s, text: undefined })) }));
  // When the storage is full, the page texts of earlier reports go first. Their quotes stay.
  for (const data of [{ form, job, past }, { form, job, past: light }]) {
    try {
      return localStorage.setItem(KEY, JSON.stringify(data));
    } catch {
      /* Full or switched off: the app still works until the page is closed. */
    }
  }
}

function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "null") as Pick<State, "form" | "job" | "past"> | null;
    if (Array.isArray(saved?.form?.sources)) set({ form: saved.form, job: saved.job, past: saved.past ?? [] });
  } catch {
    localStorage.removeItem(KEY);
  }
}

async function refreshLive() {
  try {
    const s = (await (await fetch("/api/live")).json()) as { live: boolean; quota?: Quota };
    set({ live: { ready: s.live, code: s.live ? undefined : "not_configured", quota: s.quota } });
  } catch {
    set({ live: { ready: false, code: "network" } });
  }
}

class StepError extends Error {}

/** One request. The answer is a line per event; only the last one and the allowance matter here. */
async function post<T>(path: "start" | "step", body: unknown, signal: AbortSignal): Promise<T> {
  let lines: string[];
  try {
    const res = await fetch(`/api/run/${path}`, { method: "POST", signal, headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    lines = (await res.text()).split("\n").filter((l) => l.trim()); // empty lines only keep the connection open
  } catch (e) {
    if (signal.aborted) throw e;
    throw new StepError("network");
  }
  for (const line of lines) {
    let event: { type?: string; quota?: Quota; data?: T; code?: string; message?: string };
    try {
      event = JSON.parse(line);
    } catch {
      break; // cut off, or a page from the host instead of our answer
    }
    if (event.type === "quota") set({ live: { ready: true, quota: event.quota } });
    if (event.type === "result") return event.data as T;
    if (event.type === "error") throw new StepError(isKnownError(event.message ?? "") ? event.message : event.code);
  }
  throw new StepError("internal");
}

const sleep = (ms: number, signal: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const timer = setTimeout(resolve, ms);
    signal.addEventListener("abort", () => (clearTimeout(timer), reject(signal.reason)), { once: true });
  });

async function go() {
  if (running || !state.job) return;
  const own = (running = new AbortController());
  const { signal } = own;
  set({ error: undefined, activity: { kind: "start" } });
  try {
    await advance(state.job, {
      post: (path, body) => post(path, body, signal),
      sleep: (ms) => sleep(ms, signal),
      worthAgain: (e) => e instanceof StepError && ["timeout", "bad_answer"].includes(e.message),
      update: (job, activity) => !signal.aborted && set({ job, activity }),
    });
  } catch (e) {
    if (!signal.aborted) set({ error: e instanceof StepError ? e.message : "internal" });
  }
  if (running === own) {
    running = undefined;
    set({ activity: undefined });
  }
}

function halt() {
  running?.abort();
  running = undefined;
}

const editJob = (change: (job: Job) => Partial<Job>) => state.job && set({ job: { ...state.job, ...change(state.job) } });
const editSheet = (slot: string, change: Partial<Sheet>) =>
  editJob((job) => ({ sheets: job.sheets.map((s) => (s.slot === slot ? { slot: s.slot, url: s.url, ...change } : s)) }));

/** Puts the open report with the earlier ones. A run without a result is not kept. */
const shelve = () => (state.job?.report && !state.job.empty ? [state.job, ...state.past].slice(0, KEEP) : state.past);
const editEntry = (url: string, change: Partial<Entry>) => ({ ...state.form, sources: state.form.sources.map((s) => (s.url === url ? { ...s, ...change } : s)) });
const reset = { job: undefined, activity: undefined, error: undefined };

export const desk = {
  setForm: (form: Form) => set({ form }),
  /** Writes a report from the ticked sources. The open report moves to the earlier ones. */
  start(form: Form) {
    halt();
    const sheets = form.sources.filter((s) => s.on).slice(0, PER_REPORT).map(({ url, text }, i) => ({ slot: `S${i + 1}`, url, given: text }));
    set({ past: shelve(), form: { ...form, question: "" }, error: undefined, job: { id: String(Date.now()), question: form.question, sheets, dropped: [] } });
    startedAt = Date.now();
    void go();
  },
  resume: () => void go(),
  stop() {
    // Stop takes the place of the send button. The second half of a double click is not meant for it.
    if (Date.now() - startedAt < 600) return;
    halt();
    set({ activity: undefined });
  },
  skip(slot: string, failed: Reason) {
    editSheet(slot, { failed, skipped: true });
    void go();
  },
  replace(slot: string, url: string) {
    const old = state.job?.sheets.find((s) => s.slot === slot)?.url;
    if (old) set({ form: editEntry(old, { url, text: undefined }) });
    editJob((job) => ({ sheets: job.sheets.map((s) => (s.slot === slot ? { slot, url } : s)) }));
    void go();
  },
  /** Returns the code of a problem with the text, or nothing when it was taken. */
  async paste(slot: string, url: string, text: string): Promise<string | undefined> {
    if (!state.job?.run) return "run_expired";
    try {
      const r = await post<{ page: Sheet["page"]; token: string; text: string }>(
        "step",
        { action: "paste", run: state.job.run, slot, url, text },
        new AbortController().signal,
      );
      editSheet(slot, { page: r.page, token: r.token, text: r.text });
      set({ form: editEntry(url, { text }) });
      void go();
    } catch (e) {
      return e instanceof StepError ? e.message : "internal";
    }
  },
  /** Goes on with the checked draft when the second try for failed sentences does not work. */
  withoutRepair() {
    editJob(finish);
    set({ error: undefined });
  },
  drop: (id: string) => editJob((j) => ({ dropped: [...j.dropped, id] })),
  keep: (id: string) => editJob((j) => ({ dropped: j.dropped.filter((d) => d !== id) })),
  release: (name: string) => editJob(() => ({ released: { name, at: new Date().toISOString() } })),
  reopen: () => editJob(() => ({ released: undefined })),
  /** The same question and sources from the beginning. */
  again() {
    const { question, sheets } = state.job!;
    desk.start({ question, sources: sheets.map((s) => ({ url: s.url, on: true, text: s.page?.origin === "pasted" ? s.text : s.given })) });
  },
  /** Back to the question. A finished report stays with the earlier ones. */
  edit() {
    halt();
    set({ ...reset, past: shelve(), form: { ...state.form, question: state.job?.question ?? state.form.question } });
  },
  fresh() {
    halt();
    set({ ...reset, past: shelve(), form: blank.form });
  },
  open(id: string) {
    const job = state.past.find((j) => j.id === id);
    if (!job) return;
    halt();
    const past = shelve().filter((j) => j.id !== id);
    set({ ...reset, past, job, form: { question: "", sources: job.sheets.map((s) => ({ url: s.url, on: !s.failed, text: s.page?.origin === "pasted" ? s.text : undefined })) } });
  },
  /** Deletes one report from this browser, the open one or an earlier one. */
  remove(id: string) {
    if (state.job?.id !== id) return set({ past: state.past.filter((j) => j.id !== id) });
    halt();
    set({ ...reset, form: blank.form });
  },
  wipe() {
    halt();
    set({ ...blank, ...reset });
    localStorage.removeItem(KEY);
  },
};
