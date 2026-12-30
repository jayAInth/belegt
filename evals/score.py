"""Compute evals/results/summary.json from the saved reports and grades. Needs no model.

python evals/score.py          write the summary
python evals/score.py --check  fail if the saved summary does not match (used in CI)
"""

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from belegt.models import Report, Sentence
from belegt.quotes import MAX_QUOTE_CHARS, missing_numbers

HERE = Path(__file__).parent
RESULTS = HERE / "results"
SYSTEMS = {
    "graph": "Multi-step graph",
    "single": "Single agent",
    "single_checked": "Single agent + code checks",
}


def score(
    sentences: list[Sentence], grades: dict[str, Any], checklist: list[dict[str, str]]
) -> dict[str, Any]:
    facts = [s for s in sentences if s.kind == "fact"]
    citations = [c for s in sentences for c in s.citations]
    text = "\n".join(s.text for s in sentences)
    return {
        "sentences": len(sentences),
        "facts": len(facts),
        "facts_supported": sum(grades[s.id]["grade"] == "supported" for s in facts),
        "facts_partly": sum(grades[s.id]["grade"] == "partly" for s in facts),
        "facts_unsupported": sum(grades[s.id]["grade"] == "unsupported" for s in facts),
        "assessments": len(sentences) - len(facts),
        "assessments_supported": sum(
            grades[s.id]["grade"] == "supported" for s in sentences if s.kind == "assessment"
        ),
        "citations": len(citations),
        "citations_valid": sum(c.found for c in citations),
        "facts_passing_code_checks": sum(not s.problems for s in facts),
        "checklist": len(checklist),
        "checklist_covered": sum(bool(re.search(c["pattern"], text)) for c in checklist),
    }


def load(path: Path) -> tuple[dict[str, Any], Report, dict[str, Any]]:
    data = json.loads(path.read_text("utf-8"))
    judged = json.loads(path.with_suffix(".judge.json").read_text("utf-8"))
    if judged["report_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise SystemExit(f"{path} changed after it was graded; run evals/judge.py again")
    return data, Report.model_validate(data["report"]), judged


def check_saved(report: Report, path: Path) -> None:
    """The saved files must hold up on their own: short quotes, numbers inside the quotes."""
    for s in report.sentences():
        if any(len(c.quote) > MAX_QUOTE_CHARS for c in s.citations if c.found):
            raise SystemExit(f"{path}: quote too long to publish")
        if path.stem == "graph" and s.kind == "fact":
            quotes = [c.quote for c in s.citations]
            figures = [n for n in missing_numbers(s.text, quotes, [""]) if len(n) != 4]
            if s.problems or not quotes or figures:
                raise SystemExit(f"{path}: {s.id} is published without support")


def summarise() -> dict[str, Any]:
    topics = json.loads((HERE / "topics.json").read_text("utf-8"))
    rows = []
    totals: dict[str, dict[str, dict[str, int]]] = {
        group: {name: {} for name in SYSTEMS} for group in ("all", "held_out")
    }
    models, judges, dates = set(), set(), set()
    for topic in topics:
        row: dict[str, Any] = {"topic": topic["id"], "question": topic["question"]}
        row |= {"held_out": topic.get("held_out", False), "systems": {}}
        for system in ("graph", "single"):
            path = RESULTS / topic["id"] / f"{system}.json"
            data, report, judged = load(path)
            check_saved(report, path)
            models.add(report.model)
            judges.add(judged["judge"])
            dates.add(data["run_date"])
            every = report.sentences()
            row["systems"][system] = (
                score(every, judged["grades"], topic["checklist"]) | data["usage"]
            )
            if system == "single":
                kept = [s for s in every if not s.problems]
                row["systems"]["single_checked"] = (
                    score(kept, judged["grades"], topic["checklist"]) | data["usage"]
                )
        for name, values in row["systems"].items():
            for group in ("all", "held_out") if row["held_out"] else ("all",):
                total = totals[group][name]
                for key, value in values.items():
                    total[key] = total.get(key, 0) + value
        rows.append(row)
    return {
        "labels": SYSTEMS,
        "writer_models": sorted(models),
        "judge_models": sorted(judges),
        "run_dates": sorted(dates),
        "topics": rows,
        "totals": totals,
    }


def share(part: int, whole: int) -> str:
    return f"{part}/{whole} ({part / whole:.0%})"


def table(summary: dict[str, Any], group: str) -> str:
    lines = [
        "| System | Facts supported | Citations found on page | Checklist covered | Tokens |",
        "|---|---|---|---|---|",
    ]
    for name, label in summary["labels"].items():
        t = summary["totals"][group][name]
        cells = [
            label,
            share(t["facts_supported"], t["facts"]),
            share(t["citations_valid"], t["citations"]),
            share(t["checklist_covered"], t["checklist"]),
            f"{t['input_tokens'] + t['output_tokens']:,}",
        ]
        lines.append(f"| {' | '.join(cells)} |")
    return "\n".join(lines)


def main() -> None:
    summary = summarise()
    text = json.dumps(summary, ensure_ascii=False, indent=1) + "\n"
    target = RESULTS / "summary.json"
    if "--check" in sys.argv:
        if target.read_text("utf-8") != text:
            raise SystemExit("summary.json does not match the saved results; run evals/score.py")
        readme = (HERE.parent / "README.md").read_text("utf-8")
        if any(table(summary, group) not in readme for group in summary["totals"]):
            raise SystemExit("a results table in README.md is out of date")
        print("saved results are consistent")
        return
    target.write_text(text, "utf-8")
    for group in summary["totals"]:
        print(f"\n{group}\n{table(summary, group)}")


if __name__ == "__main__":
    main()
