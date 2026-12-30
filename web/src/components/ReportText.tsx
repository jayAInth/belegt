"use client";
import { HoverCard } from "radix-ui";
import { Fragment } from "react";
import { citationKey, numberCitations } from "@/lib/format";
import { type Lang, words } from "@/lib/lang";
import { verdictOf } from "@/lib/report/checks";
import { markNumbers, numbers } from "@/lib/report/quotes";
import type { Report, Source } from "@/lib/types";
import type { Look } from "./Notebook";

/** The report as running text. Every number in a circle opens its quote in the source. */
export function ReportText({ lang, report, dropped, look }: { lang: Lang; report: Report; dropped: string[]; look: Look }) {
  const t = words(lang);
  const order = numberCitations(report);
  const sources = new Map(report.sources.map((s) => [s.id, s]));
  return (
    <div className="report" lang="de">
      {report.sections.map((section, i) => (
        <section key={i}>
          <h3>{section.heading}</h3>
          <p>
            {section.sentences.map((s) => (
              <Fragment key={s.id}>
                {/* The same can be done with the keyboard in the list of checks. */}
                <span
                  className="sentence"
                  id={`sentence-${s.id}`}
                  data-verdict={verdictOf(s)}
                  data-active={look.view.sentence === s.id || undefined}
                  data-gone={dropped.includes(s.id) || undefined}
                  onClick={() => !getSelection()?.toString() && look.select(s.id)}
                >
                  {s.kind === "assessment" && <span className="tag">Einschätzung</span>}
                  <Text gone={dropped.includes(s.id)}>{s.text.slice(0, lastWord(s.text))}</Text>
                  {/* The numbers stay with the last word, so that none of them begins a line. */}
                  <span className="tail">
                    <Text gone={dropped.includes(s.id)}>{s.text.slice(lastWord(s.text))}</Text>
                    {s.citations.map((c, n) => {
                      const source = sources.get(c.source);
                      const number = order.get(citationKey(c))!;
                      return (
                        <Cite
                          key={n}
                          label={t(`Beleg ${number}: ${source?.title ?? ""}`, `Quote ${number}: ${source?.title ?? ""}`)}
                          number={number}
                          quote={c.quote}
                          source={source}
                          sentence={s.text}
                          active={look.view.quote === c.quote && look.view.sentence === s.id}
                          hint={t("Klicken zeigt die Stelle in der Quelle", "Click to see the passage in the source")}
                          onOpen={() => look.read(c.source, c.quote, s.id)}
                        />
                      );
                    })}
                  </span>
                </span>{" "}
              </Fragment>
            ))}
          </p>
        </section>
      ))}
    </div>
  );
}

const lastWord = (text: string) => text.lastIndexOf(" ") + 1;
const Text = ({ gone, children }: { gone: boolean; children: string }) => (gone ? <del>{children}</del> : children);

type CiteProps = { label: string; number: number; quote: string; source?: Source; sentence: string; active: boolean; hint: string; onOpen: () => void };

function Cite({ label, number, quote, source, sentence, active, hint, onOpen }: CiteProps) {
  return (
    <HoverCard.Root openDelay={150} closeDelay={80}>
      <HoverCard.Trigger asChild>
        <button
          type="button"
          className="cite"
          aria-label={label}
          aria-current={active || undefined}
          onClick={(e) => {
            e.stopPropagation();
            onOpen();
          }}
        >
          {number}
        </button>
      </HoverCard.Trigger>
      <HoverCard.Portal>
        <HoverCard.Content className="quote-card" sideOffset={6} collisionPadding={12}>
          <p className="card-source">{source?.title}</p>
          <blockquote>
            „<Marked text={quote} only={numbers(sentence)} />“
          </blockquote>
          <p className="meta">{hint}</p>
        </HoverCard.Content>
      </HoverCard.Portal>
    </HoverCard.Root>
  );
}

export function Marked({ text, only }: { text: string; only: Set<string> }) {
  return markNumbers(text, only).map((p, i) => (p.mark ? <mark key={i}>{p.text}</mark> : <span key={i}>{p.text}</span>));
}
