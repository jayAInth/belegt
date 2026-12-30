"""Command line: belegt demo | run | resume | list | show | approve | reject | export | serve"""

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Any

from .config import Budget, ConfigError
from .export import to_html, to_markdown
from .models import Approval, Report
from .runner import RunError, Runner, with_limits
from .tracing import configure_from_env


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="belegt", description="Market reports with checked quotes."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="run the graph on invented pages, without a key")

    run = sub.add_parser("run", help="research a question")
    run.add_argument("question")
    run.add_argument("--url", action="append", default=[], help="page to read; repeat for more")
    resume = sub.add_parser("resume", help="continue a paused or interrupted run")
    resume.add_argument("run_id")
    for cmd in (run, resume):
        cmd.add_argument("--max-model-calls", type=int)
        cmd.add_argument("--max-tokens", type=int)
        cmd.add_argument("--max-seconds", type=int)
    run.add_argument("--max-pages", type=int)

    sub.add_parser("list", help="show all runs")
    show = sub.add_parser("show", help="show the draft and the steps of a run")
    show.add_argument("run_id")
    approve = sub.add_parser("approve", help="publish a checked draft")
    approve.add_argument("run_id")
    approve.add_argument("--drop", action="append", default=[], help="sentence ID to leave out")
    reject = sub.add_parser("reject", help="do not publish a draft")
    reject.add_argument("run_id")
    for cmd in (approve, reject):
        cmd.add_argument("--by", required=True, help="who decides; stored with the report")
        cmd.add_argument("--note", default="")
    export = sub.add_parser("export", help="write a published report to a file")
    export.add_argument("run_id")
    export.add_argument("file", type=Path, help="ends in .md or .html")
    serve = sub.add_parser("serve", help="start the HTTP API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    return parser


def _print_events(events: list[dict[str, Any]]) -> None:
    for e in events:
        tokens = e["input_tokens"] + e["output_tokens"]
        print(
            f"  {e['agent']:<10} {e['step']:<10} {e['summary']}"
            + (f" [{tokens} tokens]" if tokens else "")
        )


def _print_draft(draft: dict[str, Any]) -> None:
    print(f"\n{draft['title']}\n")
    for section in draft["sections"]:
        print(f"## {section['heading']}")
        for s in section["sentences"]:
            label = " (Einschätzung)" if s["kind"] == "assessment" else ""
            print(f"  {s['id']}{label} {s['text']}")
            for c in s["citations"]:
                print(f"       {c['source']}: „{c['quote']}“")
    if draft.get("removed"):
        print("\nRemoved by the checks:")
        for s in draft["removed"]:
            print(f"  {s['id']} {s['text']}\n       {'; '.join(s['problems'])}")
    print("\nSources:")
    for source in draft["sources"]:
        print(f"  {source['id']} {source['title']} - {source['url']}")


def _show(runner: Runner, run: dict[str, Any]) -> int:
    if run["mode"] == "demo":
        print("DEMO: invented pages, recorded model answers. Not a finding about a real market.")
    print(f"Run {run['id']}: {run['status']}")
    _print_events(runner.store.events(run["id"]))
    if run["report"]:
        _print_draft(run["report"])
    if run["reason"]:
        print(f"\n{run['reason']}")
    if run["status"] == "awaiting_approval":
        print(f'\nNext: belegt approve {run["id"]} --by "Your name"   (or: reject)')
    elif run["status"] == "published":
        print(f"\nNext: belegt export {run['id']} report.html")
    return 0 if run["status"] in ("awaiting_approval", "published") else 1


async def _dispatch(runner: Runner, args: argparse.Namespace) -> int:
    match args.command:
        case "demo":
            run_id = runner.create("", [], mode="demo")
            return _show(runner, await runner.execute(run_id))
        case "run":
            limits = with_limits(
                Budget(),
                max_model_calls=args.max_model_calls,
                max_tokens=args.max_tokens,
                max_seconds=args.max_seconds,
                max_pages=args.max_pages,
            )
            run_id = runner.create(args.question, args.url, limits)
            print(f"Run {run_id} started. If it is interrupted: belegt resume {run_id}")
            return _show(runner, await runner.execute(run_id))
        case "resume":
            names = ("max_model_calls", "max_tokens", "max_seconds")
            changes = {n: v for n in names if (v := getattr(args, n)) is not None}
            return _show(runner, await runner.resume(args.run_id, changes))
        case "approve" | "reject":
            decision = Approval(
                approved=args.command == "approve",
                reviewer=args.by,
                note=args.note,
                drop=getattr(args, "drop", []),
            )
            run = await runner.decide(args.run_id, decision)
            print(f"Run {run['id']}: {run['status']}")
            if run["status"] == "published":
                print(f"Next: belegt export {run['id']} report.html")
            return 0
        case "list":
            for run in runner.store.list_runs():
                print(f"{run['id']}  {run['status']:<18} {run['mode']:<5} {run['question'][:80]}")
            return 0
        case "show":
            _show(runner, runner.get(args.run_id))
            return 0
        case "export":
            run = runner.get(args.run_id)
            if run["status"] != "published":
                raise RunError(f"Run {args.run_id} is {run['status']}; only published runs export.")
            report = Report.model_validate(run["report"])
            writers = {".md": to_markdown, ".html": to_html}
            if args.file.suffix not in writers:
                raise RunError("The file name must end in .md or .html.")
            args.file.write_text(writers[args.file.suffix](report), "utf-8")
            print(f"Wrote {args.file}")
            return 0
    raise AssertionError(args.command)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    configure_from_env()
    if args.command == "serve":
        import uvicorn

        from .api import create_app

        if args.host not in ("127.0.0.1", "localhost") and not os.environ.get("BELEGT_API_TOKEN"):
            print("Set BELEGT_API_TOKEN before listening on another address.", file=sys.stderr)
            return 2
        uvicorn.run(create_app(Runner()), host=args.host, port=args.port)
        return 0
    runner = Runner()
    try:
        return asyncio.run(_dispatch(runner, args))
    except (ConfigError, RunError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    finally:
        runner.close()


if __name__ == "__main__":
    sys.exit(main())
