import type { Metadata } from "next";
import { ReportView } from "@/components/ReportView";
import { Timeline } from "@/components/Timeline";
import { getRun, summary } from "@/lib/data";
import { count, date, tokens } from "@/lib/format";

type Props = { params: Promise<{ topic: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  return summary.topics.map((t) => ({ topic: t.topic }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { topic } = await params;
  return { title: getRun(topic, "graph").report.title };
}

export default async function ReportPage({ params }: Props) {
  const { topic } = await params;
  const run = getRun(topic, "graph");
  const single = getRun(topic, "single");
  const { report } = run;

  return (
    <>
      <section className="report-head">
        <p className="label">Saved run, {date(report.created_at)}</p>
        <h1 lang="de">{report.question}</h1>
        <p className="small">
          Written by {report.model}. {run.usage.model_calls} model calls, {count(tokens(run))}{" "}
          tokens. Released by the evaluation script, not by a person.
        </p>
      </section>

      <ReportView report={report} />

      <section>
        <h2>What the agents did</h2>
        <Timeline events={run.events} />
      </section>

      {report.removed.length > 0 && (
        <section>
          <h2>Sentences that were removed</h2>
          <ul className="failed" lang="de">
            {report.removed.map((s) => (
              <li key={s.id}>
                <q>{s.text}</q>
                <span>{s.problems.join("; ")}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2>Pages that were opened</h2>
        <ul lang="de">
          {report.sources.map((s) => (
            <li key={s.id}>
              <a href={s.url} rel="noreferrer">
                {s.title}
              </a>
              , {s.publisher}
            </li>
          ))}
        </ul>
      </section>

      <details className="alternative">
        <summary>
          The same question answered by a single agent ({count(tokens(single))} tokens)
        </summary>
        <p className="small">
          Saved run, {date(single.report.created_at)}. Not filtered: sentences that fail the code
          checks are underlined.
        </p>
        <ReportView report={single.report} />
      </details>
    </>
  );
}
