import type { Metadata } from "next";
import Link from "next/link";
import { Results } from "@/components/Results";
import { getGrades, getRun, summary } from "@/lib/data";
import { date, sentencesOf } from "@/lib/format";
import type { Grade } from "@/lib/types";

export const metadata: Metadata = { title: "Graph or single agent?" };

const SYSTEMS = ["graph", "single"] as const;

export default function Comparison() {
  const weak = summary.topics.flatMap(({ topic }) =>
    SYSTEMS.flatMap((system) => {
      const grades = getGrades(topic, system);
      return sentencesOf(getRun(topic, system).report)
        .filter((s) => s.kind === "fact" && grades[s.id]?.grade !== "supported")
        .map((s) => ({ topic, system, text: s.text, ...(grades[s.id] as Grade) }));
    }),
  );
  const heldOut = summary.topics.filter((t) => t.held_out).length;
  const days = [...new Set(summary.run_dates)].map(date).join(" and ");

  return (
    <>
      <section className="intro">
        <h1>Do several agents beat one?</h1>
        <p>
          The same question, the same stored pages and the same model, once through the graph and
          once in a single call. With a few known pages, the single call was more accurate and
          cheaper. The graph covered more key facts only on the solar topic, which has the
          longest sources. Saved runs of {days}.
        </p>
      </section>

      <section>
        <h2>All {summary.topics.length} topics</h2>
        <Results
          systems={summary.totals.all}
          labels={summary.labels}
          caption={`Sum over ${summary.topics.length} topics, one run each`}
        />
      </section>

      <section>
        <h2>Only the {heldOut} topics never used during development</h2>
        <p>
          The graph&apos;s reviewer step was corrected after its first runs on the other topics. The
          single agent&apos;s prompt was not. These topics were added after the last change to
          either, so they are the fairer comparison, but a small one.
        </p>
        <Results
          systems={summary.totals.held_out}
          labels={summary.labels}
          caption={`Sum over ${heldOut} topics, one run each`}
        />
      </section>

      <section>
        <h2>What the columns mean</h2>
        <dl>
          <dt>Facts supported</dt>
          <dd>
            Share of factual sentences that a larger model ({summary.judge_models.join(", ")}) found
            fully backed by the cited pages. It did not know which system wrote them. No person has
            checked its grades.
          </dd>
          <dt>Quotes on page</dt>
          <dd>Share of citations whose quote appears word for word in the stored page text.</dd>
          <dt>Checklist covered</dt>
          <dd>
            Share of eight key facts per topic, written down from the pages before the runs, that a
            fixed text pattern finds in the report.
          </dd>
          <dt>Single agent + code checks</dt>
          <dd>
            The single agent&apos;s report after deleting sentences that fail the two checks that
            need no model. It costs no extra tokens.
          </dd>
          <dt>Tokens</dt>
          <dd>
            As reported by the endpoint, including about 600 tokens of fixed overhead in every
            call, which weighs more on the graph.
          </dd>
        </dl>
      </section>

      <section>
        <h2>Topic by topic</h2>
        {summary.topics.map((t) => (
          <div key={t.topic} className="topic">
            <h3 lang="de">
              <Link href={`/reports/${t.topic}/`}>{t.question}</Link>
            </h3>
            <Results systems={t.systems} labels={summary.labels} caption={`Topic: ${t.topic}${t.held_out ? " (not used during development)" : ""}`} />
          </div>
        ))}
      </section>

      <section>
        <h2>Published facts the judge did not accept</h2>
        {weak.length === 0 ? (
          <p>None in this set.</p>
        ) : (
          <ul className="failed" lang="de">
            {weak.map((w) => (
              <li key={`${w.system}-${w.topic}-${w.text}`}>
                <p className="small" lang="en">
                  {summary.labels[w.system]}, {w.topic}: {w.grade}
                </p>
                <q>{w.text}</q>
                <span>{w.reason}</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h2>Limits of this test</h2>
        <ul>
          <li>{summary.topics.length} topics and one run each. Small differences between the systems mean nothing.</li>
          <li>The pages were chosen by hand, so this does not measure search.</li>
          <li>The key-fact checklists were written by the developer, not by an independent person.</li>
          <li>Writer and judge come from the same vendor and may share blind spots.</li>
        </ul>
      </section>
    </>
  );
}
