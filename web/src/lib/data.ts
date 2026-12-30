import "server-only";
import { readFileSync } from "node:fs";
import path from "node:path";
import questions from "@/examples/questions.json";
import type { Example, Grade, Run, Summary } from "./types";

/** Saved results. They are read while the pages are built, never when a visitor opens them. */
const web = process.cwd();
const read = <T>(...parts: string[]) => JSON.parse(readFileSync(path.join(/* turbopackIgnore: true */ web, ...parts), "utf-8")) as T;
const results = ["..", "evals", "results"];

export const summary = read<Summary>(...results, "summary.json");
export const getRun = (topic: string, system: "graph" | "single") => read<Run>(...results, topic, `${system}.json`);
export const getGrades = (topic: string, system: "graph" | "single") =>
  read<{ grades: Record<string, Grade> }>(...results, topic, `${system}.judge.json`).grades;

/** Runs of this web app for the prepared questions. */
export const examples = questions.map((q) => ({ ...q, saved: read<Example>("src", "examples", `${q.id}.json`) }));
/** Reports of the Python version from the evaluation. */
export const studies = summary.topics.map(({ topic, question }) => ({ id: `study-${topic}`, topic, question }));
