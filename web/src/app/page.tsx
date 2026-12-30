import Link from "next/link";
import { Results } from "@/components/Results";
import { getRun, summary } from "@/lib/data";
import { date, sentencesOf } from "@/lib/format";

export default function Home() {
  const runs = summary.topics.map((t) => ({ ...t, run: getRun(t.topic, "graph") }));
  const first = runs[0]!.run.report;
  const example = sentencesOf(first).find((s) => s.kind === "fact" && s.citations.length > 0)!;
  const quote = example.citations[0]!;
  const source = first.sources.find((s) => s.id === quote.source)!;

  return (
    <>
      <section className="intro">
        <h1>German market reports where each fact shows the quote it rests on</h1>
        <p>
          A set of agents opens public web pages, collects quotes, writes a report in German and
          checks it. A sentence whose quote is not on the page, or whose number is not in the
          quote, does not get published. If nothing usable is found, there is no report.
        </p>
      </section>

      <figure className="specimen">
        <figcaption>
          One sentence from a saved run of {date(first.created_at)}, and its evidence
        </figcaption>
        <p className="claim" lang="de">
          {example.text}
        </p>
        <blockquote lang="de">{quote.quote}</blockquote>
        <p className="small" lang="de">
          {source.publisher}: {source.title}
        </p>
      </figure>

      <section id="reports">
        <h2>Saved reports</h2>
        <ul className="report-list">
          {runs.map(({ topic, question, run }) => {
            const sentences = sentencesOf(run.report);
            const facts = sentences.filter((s) => s.kind === "fact").length;
            return (
              <li key={topic}>
                <Link href={`/reports/${topic}/`} lang="de">
                  {run.report.title}
                </Link>
                <p lang="de">{question}</p>
                <p className="small">
                  Saved run, {date(run.report.created_at)}. {facts} facts from{" "}
                  {run.report.sources.length} pages, sentences removed: {run.report.removed.length}.
                </p>
              </li>
            );
          })}
        </ul>
      </section>

      <section>
        <h2>Is it better than one agent?</h2>
        <p>
          Not on these topics. A single agent with the same pages had more fully supported facts for
          about a third of the tokens. The graph covered clearly more key facts on one topic with long, messy sources, and no
          more on the others.
        </p>
        <Results systems={summary.totals.all} labels={summary.labels} caption={`${summary.topics.length} topics, one run each`} />
        <p>
          <Link href="/comparison/">How this was measured, topic by topic</Link>
        </p>
      </section>

      <section>
        <h2>Run it yourself</h2>
        <p>The demo needs no key. It uses invented pages and recorded answers, and says so.</p>
        <pre tabIndex={0}>
          <code>{`git clone https://github.com/jayAInth/belegt.git belegt
cd belegt
uv sync
uv run belegt demo`}</code>
        </pre>
      </section>
    </>
  );
}
