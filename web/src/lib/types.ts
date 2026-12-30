export type Citation = { source: string; quote: string; found: boolean };
export type Sentence = {
  id: string;
  kind: "fact" | "assessment";
  text: string;
  citations: Citation[];
  problems: string[];
};
export type Source = {
  id: string;
  url: string;
  title: string;
  publisher: string;
  fetched_at: string;
  /** "pasted": the visitor supplied the text, so nothing was checked on the web. Missing in older saved runs. */
  origin?: "web" | "pasted";
};
export type Report = {
  question: string;
  title: string;
  model: string;
  created_at: string;
  sections: { heading: string; sentences: Sentence[] }[];
  sources: Source[];
  removed: Sentence[];
  approval: { reviewer: string; at?: string } | null;
};
export type RunEvent = {
  seq: number;
  agent: string;
  step: string;
  summary: string;
  data: Record<string, unknown>;
  input_tokens: number;
  output_tokens: number;
  model_calls: number;
};
export type Run = {
  topic: string;
  run_date: string;
  usage: { input_tokens: number; output_tokens: number; model_calls: number };
  report: Report;
  events: RunEvent[];
};
export type Grade = { grade: "supported" | "partly" | "unsupported"; reason: string };
export type SystemId = "graph" | "single" | "single_checked";
export type Score = {
  sentences: number;
  facts: number;
  facts_supported: number;
  facts_partly: number;
  facts_unsupported: number;
  assessments: number;
  assessments_supported: number;
  citations: number;
  citations_valid: number;
  facts_passing_code_checks: number;
  checklist: number;
  checklist_covered: number;
  input_tokens: number;
  output_tokens: number;
  model_calls: number;
};
export type Summary = {
  labels: Record<SystemId, string>;
  writer_models: string[];
  judge_models: string[];
  run_dates: string[];
  topics: { topic: string; question: string; held_out: boolean; systems: Record<SystemId, Score> }[];
  totals: Record<"all" | "held_out", Record<SystemId, Score>>;
};
/** A saved run of the web app, written by `scripts/record-examples.ts`. */
export type Example = {
  id: string;
  saved_at: string;
  requests: number;
  retries: number;
  quotes: number;
  rejected: number;
  report: Report;
};
