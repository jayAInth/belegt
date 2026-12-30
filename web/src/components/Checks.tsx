"use client";
import { ChevronDown, CircleCheck, CircleDashed, CircleX, Copy, FileCode, FileText, Lightbulb, LoaderCircle, Lock, PenLine, Printer, TextQuote, Undo2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { quotesOf } from "@/lib/desk/items";
import { problemText } from "@/lib/desk/messages";
import type { Job } from "@/lib/desk/run";
import { citationKey, numberCitations } from "@/lib/format";
import { type Lang, words } from "@/lib/lang";
import { VERDICTS, type Verdict } from "@/lib/report/checks";
import { released, toHtml, toMarkdown, toText } from "@/lib/report/export";
import { numbers } from "@/lib/report/quotes";
import type { Report, Sentence } from "@/lib/types";
import type { Decide, Look } from "./Notebook";
import { Release } from "./Release";
import { Marked } from "./ReportText";
import { IconButton } from "./ui";

const ICONS = { supported: CircleCheck, partly: CircleDashed, assessment: Lightbulb, failed: CircleX };
export function VerdictIcon({ verdict }: { verdict: Verdict }) {
  const Icon = ICONS[verdict];
  return <Icon className={`tone-${verdict}`} aria-hidden />;
}

export function verdictName(lang: Lang, v: Verdict): string {
  const t = words(lang);
  return { supported: t("Belegt", "Supported"), partly: t("Teilweise belegt", "Partly supported"), assessment: t("Einschätzung", "Assessment"), failed: t("Nicht belegt", "Not supported") }[v];
}
function verdictText(lang: Lang, v: Verdict): string {
  const t = words(lang);
  return {
    supported: t("Zitat und alle Zahlen stehen auf der Seite.", "The quote and all numbers are on the page."),
    partly: t("Das Zitat stimmt. Eine Jahreszahl steht an anderer Stelle der Seite.", "The quote is right. A year stands elsewhere on the page."),
    assessment: t("Folgerung der KI, keine Tatsache.", "A conclusion of the AI, not a fact."),
    failed: t("Durchgefallen und nicht im Bericht.", "Failed the check and is not in the report."),
  }[v];
}

type Take = "copy" | "print" | "html" | "md";

const fileName = (title: string) =>
  title.toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "bericht";

function save(report: Report, content: string, type: string, ending: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([content], { type: `${type};charset=utf-8` }));
  link.download = `${fileName(report.title)}.${ending}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

type Props = { lang: Lang; job?: Job; groups?: Record<Verdict, Sentence[]>; total: number; running: boolean; look: Look; decide: Decide };

export function Checks({ lang, job, groups, total, running, look, decide }: Props) {
  const t = words(lang);
  const [note, setNote] = useState("");
  const [asking, setAsking] = useState<{ then?: Take }>();
  const report = job?.report;
  const usable = report && !job.empty;
  const left = total - (job?.dropped.length ?? 0);

  if (!job || !groups || !report) {
    const quotes = job?.sheets.flatMap((s) => quotesOf(s).map((quote) => ({ quote, slot: s.slot }))) ?? [];
    if (quotes.length)
      return (
        <div className="panel-body checks">
          <section className="group" aria-labelledby="found">
            <h3 id="found" className="group-head still">
              <TextQuote aria-hidden />
              {quotes.length === 1 ? t("1 Zitat gefunden", "1 quote found") : t(`${quotes.length} Zitate gefunden`, `${quotes.length} quotes found`)}
            </h3>
            <ul className="rows" lang="de">
              {quotes.map((q) => (
                <li key={`${q.slot}${q.quote}`}>
                  <button type="button" className="row clamp" onClick={() => look.read(q.slot, q.quote)}>
                    {q.quote}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        </div>
      );
    return (
      <div className="panel-body checks">
        <div className="nothing">
          {running ? <LoaderCircle className="spin" aria-hidden /> : <CircleCheck aria-hidden />}
          <p>
            <strong>{running ? t("Noch keine Zitate", "No quotes yet") : t("Noch nichts zu prüfen", "Nothing to check yet")}</strong>
          </p>
          <p>{running ? t("Gefundene Zitate erscheinen hier.", "Quotes appear here as they are found.") : t("Hier steht später jeder Satz des Berichts und ob sein Zitat und seine Zahlen auf der Seite stehen.", "Later this lists every sentence of the report and whether its quote and its numbers are on the page.")}</p>
        </div>
      </div>
    );
  }

  const run = (what: Take, approval: Report["approval"]) => {
    const final = released(report, job.dropped, approval);
    if (what === "html") save(final, toHtml(final), "text/html", "html");
    if (what === "md") save(final, toMarkdown(final), "text/markdown", "md");
    // The print version is on the page only after the release has been drawn.
    if (what === "print") setTimeout(() => window.print(), 100);
    if (what === "copy")
      navigator.clipboard.writeText(toText(final)).then(
        () => setNote(t("Text kopiert.", "Text copied.")),
        () => setNote(t("Kopieren ist hier nicht erlaubt. Laden Sie den Bericht herunter.", "Copying is not allowed here. Download the report instead.")),
      );
    else setNote("");
  };
  const take = (what: Take) => (job.released ? run(what, { reviewer: job.released.name, at: job.released.at }) : setAsking({ then: what }));
  const tiles: [Take, string, typeof Copy][] = [
    ["copy", t("Text kopieren", "Copy text"), Copy],
    ["print", t("Drucken, PDF", "Print, PDF"), Printer],
    ["html", t("Als Webseite (HTML)", "Web page (HTML)"), FileCode],
    ["md", t("Als Markdown", "Markdown"), FileText],
  ];

  return (
    <>
      <div className="panel-body checks">
        {usable && (
          <div className="tiles">
            {tiles.map(([what, name, Icon]) => (
              <button key={what} type="button" disabled={left === 0} onClick={() => take(what)}>
                <span>
                  <Icon aria-hidden />
                  {!job.released && <Lock className="end" aria-hidden />}
                </span>
                {name}
                {!job.released && <span className="visually-hidden"> ({t("zuerst freigeben", "release first")})</span>}
              </button>
            ))}
          </div>
        )}
        <p role="status" className="note-line">
          {note}
        </p>
        {VERDICTS.filter((v) => groups[v].length).map((v) => (
          <Group key={v} lang={lang} verdict={v} sentences={groups[v]} job={job} report={report} look={look} decide={decide} />
        ))}
      </div>
      {usable && (
        <footer className="panel-foot">
          <p>
            {job.released
              ? t("Freigegeben. Der Bericht liegt nur in diesem Browser.", "Released. The report is kept only in this browser.")
              : t("Geprüft sind Wörter und Zahlen, nicht der Sinn. Ob ein Satz sein Zitat richtig wiedergibt, beurteilen Sie.", "Words and numbers are checked, not meaning. Whether a sentence says the same as its quote is for you to judge.")}
          </p>
          {job.released ? (
            <button key="reopen" type="button" className="pill" onClick={decide.reopen}>
              <PenLine aria-hidden />
              {t("Wieder bearbeiten", "Edit again")}
            </button>
          ) : (
            <button key="release" type="button" className="pill dark" disabled={left === 0} onClick={() => setAsking({})}>
              <CircleCheck aria-hidden />
              {t("Bericht freigeben", "Release report")}
            </button>
          )}
        </footer>
      )}
      {asking && (
        <Release
          lang={lang}
          left={left}
          total={total}
          onClose={() => setAsking(undefined)}
          onRelease={(name) => {
            decide.release(name);
            if (asking.then) run(asking.then, { reviewer: name, at: new Date().toISOString() });
          }}
        />
      )}
    </>
  );
}

type GroupProps = { lang: Lang; verdict: Verdict; sentences: Sentence[]; job: Job; report: Report; look: Look; decide: Decide };

function Group({ lang, verdict, sentences, job, report, look, decide }: GroupProps) {
  const [open, setOpen] = useState(true);
  const active = sentences.some((s) => s.id === look.view.sentence);
  const shown = open || active;
  return (
    <section className="group" aria-labelledby={`group-${verdict}`}>
      <h3 id={`group-${verdict}`}>
        <button type="button" className="group-head" aria-expanded={shown} onClick={() => (active && look.select(undefined), setOpen(!shown))}>
          <VerdictIcon verdict={verdict} />
          {verdictName(lang, verdict)}
          <span className="number">{sentences.length}</span>
          <ChevronDown className="end" aria-hidden />
        </button>
      </h3>
      {shown && (
        <>
          <p className="meta group-text">{verdictText(lang, verdict)}</p>
          <ul className="rows">
            {sentences.map((s) => (
              <Row key={s.id} lang={lang} sentence={s} gone={job.dropped.includes(s.id)} fixed={verdict === "failed" || Boolean(job.released)} report={report} look={look} decide={decide} />
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function Row({ lang, sentence: s, gone, fixed, report, look, decide }: { lang: Lang; sentence: Sentence; gone: boolean; fixed: boolean; report: Report; look: Look; decide: Decide }) {
  const t = words(lang);
  const active = look.view.sentence === s.id;
  const order = numberCitations(report);
  const id = `check-${s.id}`;

  useEffect(() => {
    if (!active) return;
    const show = () => {
      for (const el of [document.getElementById(id), document.getElementById(`sentence-${s.id}`)]) el?.scrollIntoView({ block: "nearest" });
    };
    show();
    // Opening a source changes the width of the report, and its lines move.
    const timer = setTimeout(show, 200);
    return () => clearTimeout(timer);
  }, [active, id, s.id]);

  return (
    <li id={id} data-active={active || undefined} data-gone={gone || undefined}>
      <div className="check-line">
        <button type="button" className="row" aria-expanded={active} onClick={() => look.select(active ? undefined : s.id)}>
          <span className={active ? "name full-text" : "name clamp"} lang="de">
            {s.text}
          </span>
          {gone && <span className="meta">{t("Aus dem Bericht genommen", "Taken out of the report")}</span>}
          {s.problems.length > 0 && <span className="meta tone-failed">{s.problems.map((p) => problemText(lang, p)).join(" ")}</span>}
        </button>
        {!fixed && (
          <IconButton label={gone ? t("Wieder aufnehmen", "Put back") : t("Aus dem Bericht nehmen", "Take out of the report")} side="left" aria-describedby={id} onClick={() => (gone ? decide.keep(s.id) : decide.drop(s.id))}>
            {gone ? <Undo2 /> : <X />}
          </IconButton>
        )}
      </div>
      {active && (
        <ul className="evidence" aria-label={t("Zitate zu diesem Satz", "Quotes for this sentence")}>
          {s.citations.map((c, i) => {
            const source = report.sources.find((x) => x.id === c.source);
            return (
              <li key={i}>
                <button type="button" onClick={() => look.read(c.source, c.quote, s.id)} disabled={!c.found}>
                  {order.has(citationKey(c)) && <span className="cite">{order.get(citationKey(c))}</span>}
                  <span className="quote" lang="de">
                    <Marked text={c.quote} only={numbers(s.text)} />
                  </span>
                  <span className="meta">
                    {source?.publisher || source?.title}
                    {source?.origin === "pasted" && t(", von Ihnen eingefügt, nicht online geprüft", ", pasted by you, not checked online")}
                  </span>
                </button>
              </li>
            );
          })}
          {!s.citations.length && <li className="meta">{t("Zu diesem Satz gibt es kein Zitat.", "There is no quote for this sentence.")}</li>}
        </ul>
      )}
    </li>
  );
}
