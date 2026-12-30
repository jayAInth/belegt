import "server-only";
import eRechnung from "@/examples/e-rechnung.json";
import glasfaser from "@/examples/glasfaser.json";
import kiNutzung from "@/examples/ki-nutzung.json";
import nis2 from "@/examples/nis-2.json";
import questions from "@/examples/questions.json";
import summaryFile from "../../../evals/results/summary.json";
import type { Example, Grade, Run, Summary } from "./types";

/**
 * Saved results. They are bundled with the server code, because the folders beside `web` do not exist on the host
 * and example pages are made there on the first visit.
 */
type System = "graph" | "single";
/* eslint-disable @typescript-eslint/no-require-imports -- one bundled file per topic, chosen by name */
export const getRun = (topic: string, system: System): Run => require(`../../../evals/results/${topic}/${system}.json`);
export const getGrades = (topic: string, system: System): Record<string, Grade> =>
  require(`../../../evals/results/${topic}/${system}.judge.json`).grades;
/* eslint-enable @typescript-eslint/no-require-imports */

export const summary = summaryFile as unknown as Summary;

const saved: Record<string, unknown> = { "e-rechnung": eRechnung, glasfaser, "ki-nutzung": kiNutzung, "nis-2": nis2 };
/** Runs of this web app for the prepared questions. */
export const examples = questions.map((q) => ({ ...q, saved: saved[q.id] as Example }));
/** Reports of the Python version from the evaluation. */
export const studies = summary.topics.map(({ topic, question }) => ({ id: `study-${topic}`, topic, question }));
