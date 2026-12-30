"use client";

import { useEffect, useMemo, useState } from "react";
import { citationKey, date, numberCitations, quoteLink } from "@/lib/format";
import type { Citation, Report, Sentence } from "@/lib/types";

type Active = { sentence: Sentence; citation: Citation; number: number };

/** The report with its evidence beside it: hover, focus or tap a number to see the quote. */
export function ReportView({ report }: { report: Report }) {
  const numbers = useMemo(() => numberCitations(report), [report]);
  const sources = useMemo(() => new Map(report.sources.map((s) => [s.id, s])), [report]);
  const [active, setActive] = useState<Active | null>(null);

  useEffect(() => {
    if (!active) return;
    const close = (e: KeyboardEvent) => e.key === "Escape" && setActive(null);
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [active]);

  const source = active && sources.get(active.citation.source);

  return (
    <div className="report-grid">
      <article className="report" lang="de">
        <h2 className="report-title">{report.title}</h2>
        {report.sections.map((section) => (
          <section key={section.heading}>
            <h3>{section.heading}</h3>
            <p>
              {section.sentences.map((s) => (
                <span
                  key={s.id}
                  className="sentence"
                  data-kind={s.kind}
                  data-active={active?.sentence.id === s.id || undefined}
                  data-failed={s.problems.length > 0 || undefined}
                >
                  {s.kind === "assessment" && <span className="kind">Einschätzung</span>}
                  <span className="text">{s.text}</span>
                  {s.citations.map((citation) => {
                    const number = numbers.get(citationKey(citation)) ?? 0;
                    const show = () => setActive({ sentence: s, citation, number });
                    return (
                      <button
                        key={number}
                        type="button"
                        className="cite"
                        aria-label={`Beleg ${number}`}
                        aria-expanded={active?.sentence.id === s.id && active.number === number}
                        aria-controls="evidence"
                        data-missing={!citation.found || undefined}
                        onClick={show}
                        onFocus={show}
                        onPointerEnter={(e) => e.pointerType === "mouse" && show()}
                      >
                        {number}
                      </button>
                    );
                  })}{" "}
                </span>
              ))}
            </p>
          </section>
        ))}
      </article>

      <aside id="evidence" className="evidence" aria-live="polite" data-open={!!active}>
        {active && source ? (
          <>
            <div className="evidence-head">
              <span>
                Source {active.number}
                {active.citation.found ? ", quote found on page" : ", quote NOT on page"}
              </span>
              <button type="button" onClick={() => setActive(null)} aria-label="Close source">
                Close
              </button>
            </div>
            <blockquote lang="de" data-missing={!active.citation.found || undefined}>
              {active.citation.quote}
            </blockquote>
            <a
              href={
                active.citation.found ? quoteLink(source.url, active.citation.quote) : source.url
              }
              target="_blank"
              rel="noreferrer"
              lang="de"
            >
              {source.title}
            </a>
            <p className="small">
              {source.publisher}, opened {date(source.fetched_at)}
            </p>
            {active.sentence.problems.length > 0 && (
              <p className="small">Failed check: {active.sentence.problems.join("; ")}</p>
            )}
          </>
        ) : (
          <p className="small">
            Every number in the text is a source. Point at one, or tap it, to read the quote it
            rests on.
          </p>
        )}
      </aside>
    </div>
  );
}
