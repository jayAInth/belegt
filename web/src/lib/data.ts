import "server-only";
import { readFileSync } from "node:fs";
import path from "node:path";
import type { Grade, Run, Summary } from "./types";

const results = path.join(process.cwd(), "..", "evals", "results");

function read<T>(...parts: string[]): T {
  return JSON.parse(readFileSync(path.join(results, ...parts), "utf-8")) as T;
}

export const summary = read<Summary>("summary.json");

export function getRun(topic: string, system: "graph" | "single"): Run {
  return read<Run>(topic, `${system}.json`);
}

export function getGrades(topic: string, system: "graph" | "single"): Record<string, Grade> {
  return read<{ grades: Record<string, Grade> }>(topic, `${system}.judge.json`).grades;
}
