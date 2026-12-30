# Belegt

Agents research a German B2B market question on real web pages and write a German report in which
every factual sentence carries a quote that was found on the page it links to.

![A saved report with one citation open](docs/screenshot.png)

*Belegt* is German for "backed by evidence".

## Quick start

You need Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/jayAInth/belegt.git belegt
cd belegt
uv sync
uv run belegt demo
```

The demo needs no key and no network. It runs the real graph on **invented pages** with **recorded
model answers**, and says so in its output and exports.

### With your own question

Copy `.env.example` to `.env`, fill in any OpenAI-compatible endpoint that supports
`response_format` with a JSON schema, then name the pages to read:

```bash
uv run --env-file .env belegt run "Wie verbreitet ist KI in deutschen Unternehmen?" \
  --url https://www.destatis.de/DE/Presse/Pressemitteilungen/2026/11/PD26_408_52911.html
```

The run pauses with a checked draft. You decide:

```bash
uv run --env-file .env belegt approve RUN_ID --by "Your name" --drop A7
uv run belegt export RUN_ID report.html      # or report.md
```

With `BRAVE_API_KEY` set you can leave out `--url` and the planner's queries are searched.
Interrupted, failed or over budget? `belegt resume RUN_ID` continues from the last checkpoint.
`belegt serve` offers the same steps over HTTP on `127.0.0.1:8000`, with docs at `/docs`.

## How it works

```mermaid
flowchart LR
  plan([plan]) --> search --> open[open pages<br/>parallel]
  open --> extract([extract quotes<br/>parallel]) --> write([write]) --> verify([verify])
  verify -- failed once --> revise([revise]) --> verify
  verify --> settle[remove what<br/>still fails] --> approve{{person<br/>decides}} --> publish
  search -. nothing found .-> stop[stop,<br/>no report]
  open -. nothing readable .-> stop
  extract -. no evidence .-> stop
  settle -. too few facts .-> stop
```

Rounded steps call a model; the others are plain code.

- **Quotes are looked up, not trusted.** A quote must be in the stored text of the page. Every number
  in a sentence must be in its quotes.
- **A second model call reviews what code cannot see**, such as the wrong group or period.
- **Pages are fetched politely.** robots.txt and crawl delays are followed, with size and time limits.
  Private and link-local addresses are refused, also after redirects and DNS changes.
- **Every run has limits** for model calls, tokens, pages and time.

The reasons, and what was rejected, are in [docs/DECISIONS.md](docs/DECISIONS.md).

## Measured results

Eight German market questions with two or three public pages each (Destatis, Bundesnetzagentur,
Kraftfahrt-Bundesamt, BSI, ministries, IHK Köln). The graph and a single agent used the same stored
pages and the same model. **The single agent did better on accuracy and cost.** The graph's lead
on the checklist comes from one topic (`solar`, 7 of 8 against 2 of 8, with long and messy sources).
On the other seven the two are level (48 and 49 of 56).

All eight topics, one run each, 2026-12-30, written by
`claude-haiku-5-5`, graded by `claude-sonnet-5-6`:

| System | Facts supported | Citations found on page | Checklist covered | Tokens |
|---|---|---|---|---|
| Multi-step graph | 91/97 (94%) | 184/184 (100%) | 55/64 (86%) | 742,353 |
| Single agent | 90/90 (100%) | 158/162 (98%) | 51/64 (80%) | 264,875 |
| Single agent + code checks | 86/86 (100%) | 155/155 (100%) | 49/64 (77%) | 264,875 |

Only the two topics that were never used during development:

| System | Facts supported | Citations found on page | Checklist covered | Tokens |
|---|---|---|---|---|
| Multi-step graph | 24/26 (92%) | 52/52 (100%) | 15/16 (94%) | 199,504 |
| Single agent | 23/23 (100%) | 38/38 (100%) | 15/16 (94%) | 39,887 |
| Single agent + code checks | 23/23 (100%) | 38/38 (100%) | 15/16 (94%) | 39,887 |

- **Facts supported:** factual sentences the larger model found fully backed by the cited pages. It
  was not told which system wrote them. None of the misses was graded "unsupported"; all were "partly".
- **Citations found on page:** quotes that appear word for word in the stored page text.
- **Checklist covered:** eight key facts per topic, written down before the runs.
- **Code checks:** the single agent's report after deleting sentences that fail the two checks that
  need no model. This cost nothing, and also removed four sentences the judge had accepted.
- **Tokens** include about 600 per call of fixed endpoint overhead, which weighs more on the graph.

What this does not show: eight topics and one run each are few, no person has checked the grades,
writer and judge come from the same vendor, and hand-picked pages mean search was not measured.
The graph's reviewer step was corrected after its first runs on six of the topics.

To recompute the tables from the saved reports: `uv run python evals/score.py`. To repeat the runs:
`uv run --env-file .env python evals/run.py`, then `evals/judge.py` with a larger `LLM_MODEL`.

## Limits

- A quote proves that a page says something, not that it is true.
- Search is tested against the documented response format only, not against the live service.
- Number words other than two to twelve, and phrases like "doubled", are left to the reviewer model.
- The number check is strict. It also rejects "in the 3rd quarter" when the quote leaves the quarter
  out, so some sentences end up vaguer than the page.
- Tables in PDFs often lose their layout, and text inside images is not read.
- A site may ask for long pauses. Above 60 seconds the page is skipped, and the run says so.
- The API has one shared token and no user accounts. It is meant for one person or a trusted network.

## Development

```bash
uv run ruff check && uv run mypy && uv run pytest
uv run python evals/score.py --check     # saved results match summary and README
cd web && npm ci && npm run lint && npm run typecheck && npm test && npm run build
```

The site in `web/` is a static export of the saved runs. For AWS Amplify, connect the
repository and set the root directory to `web`. The settings are in `web/amplify.jsonc`.

Set `OTEL_EXPORTER_OTLP_ENDPOINT` and install the `otel` extra to send traces that follow the
OpenTelemetry GenAI conventions.

## Licence

[MIT](LICENSE). Quotes in the saved reports belong to the linked publishers.
