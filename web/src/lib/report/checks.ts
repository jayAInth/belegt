import type { Report, Sentence } from "../types";
import { missingNumbers } from "./quotes";

/**
 * What the check in code found for a sentence. It compares words and numbers, not meaning.
 * - supported: every quote is on its page and every number is in one of them
 * - partly: the same, but a year stands elsewhere on the page and not in the quote
 * - assessment: a conclusion of the AI, without numbers
 * - failed: did not pass, so it is not in the report
 */
export type Verdict = "supported" | "partly" | "assessment" | "failed";
export const VERDICTS: Verdict[] = ["supported", "partly", "assessment", "failed"];

export function verdictOf(s: Sentence): Verdict {
  if (s.problems.length || s.citations.some((c) => !c.found)) return "failed";
  if (s.kind === "assessment") return "assessment";
  if (!s.citations.length) return "failed";
  return missingNumbers(s.text, s.citations.map((c) => c.quote), []).length ? "partly" : "supported";
}

export function checksOf(report: Report): Record<Verdict, Sentence[]> {
  const groups: Record<Verdict, Sentence[]> = { supported: [], partly: [], assessment: [], failed: [] };
  for (const s of report.sections.flatMap((x) => x.sentences)) groups[verdictOf(s)].push(s);
  groups.failed.push(...report.removed);
  return groups;
}
