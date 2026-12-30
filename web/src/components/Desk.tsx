"use client";
import { EllipsisVertical, FileText, PencilLine, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { DropdownMenu } from "radix-ui";
import { useEffect, useRef, useState } from "react";
import { desk, useDesk } from "@/lib/desk/store";
import { type Lang, path, words } from "@/lib/lang";
import { Finished } from "./Finished";
import { Notebook } from "./Notebook";
import { Progress } from "./Progress";
import { Confirm } from "./ui";

export type ExampleRow = { id: string; title: string; sources: number };

/** The visitor's own notebook. What it shows depends only on the saved job, so a reload lands on the same state. */
export function Desk({ lang, examples }: { lang: Lang; examples: ExampleRow[] }) {
  const t = words(lang);
  const { form, job, activity, error } = useDesk();
  const part = !job ? "form" : job.empty ? "empty" : job.released ? "released" : job.report ? "draft" : "working";
  const before = useRef(part);
  const scroller = useRef<HTMLDivElement>(null);

  // Results replace what was on the screen, so the reader is taken to the new heading.
  useEffect(() => {
    if (before.current === part) return;
    before.current = part;
    // After a dialog has handed back the focus.
    const timer = setTimeout(() => {
      document.getElementById("desk-heading")?.focus({ preventScroll: true });
      scroller.current?.scrollTo({ top: 0 });
    }, 30);
    return () => clearTimeout(timer);
  }, [part]);

  const status = part === "draft" ? t("Entwurf", "Draft") : part === "released" ? t("Freigegeben", "Released") : undefined;
  return (
    <Notebook
      lang={lang}
      title={job?.report && !job.empty ? job.report.title : (job?.question ?? t("Neuer Bericht", "New report"))}
      job={job}
      activity={activity}
      form={form}
      onForm={desk.setForm}
      onAsk={desk.start}
      decide={desk}
      status={status && <span className={`chip ${part}`}>{status}</span>}
      menu={job && !activity ? <JobMenu lang={lang} id={job.id!} /> : undefined}
    >
      {(look, addSource) => (
        <div className="panel-body middle-body" ref={scroller}>
          {part === "form" && <Start lang={lang} examples={examples} hasSources={form.sources.length > 0} addSource={addSource} />}
          {part === "working" && <Progress lang={lang} job={job!} activity={activity} error={error} />}
          {part === "empty" && <NoReport lang={lang} question={job!.question} why={job!.empty!} />}
          {(part === "draft" || part === "released") && <Finished lang={lang} job={job!} look={look} />}
        </div>
      )}
    </Notebook>
  );
}

function Start({ lang, examples, hasSources, addSource }: { lang: Lang; examples: ExampleRow[]; hasSources: boolean; addSource: () => void }) {
  const t = words(lang);
  return (
    <div className="column start">
      <h2 id="desk-heading" className="report-title" tabIndex={-1}>
        {t("Marktbericht mit Belegen", "Market report with quotes")}
      </h2>
      <p>
        {t(
          "Fügen Sie bis zu drei öffentliche Seiten hinzu und stellen Sie unten Ihre Frage. Sie bekommen einen deutschen Entwurf, in dem jede Tatsache zu ihrem Zitat führt.",
          "Add up to three public pages and ask your question below. You get a draft in German in which every fact leads to its quote.",
        )}
      </p>
      <div className="actions">
        <button type="button" className={hasSources ? "pill" : "pill dark"} onClick={addSource}>
          <Plus aria-hidden />
          {hasSources ? t("Weitere Quelle", "Another source") : t("Erste Quelle hinzufügen", "Add the first source")}
        </button>
      </div>
      <h3>{t("Oder einen fertigen Bericht ansehen", "Or look at a finished report")}</h3>
      <ul className="rows examples">
        {examples.map((e) => (
          <li key={e.id}>
            <Link className="row" href={path(lang, `/examples/${e.id}`)}>
              <FileText aria-hidden />
              <span className="name" lang="de">
                {e.title}
              </span>
              <span className="meta">
                {t("Beispiel", "Example")} · {e.sources === 1 ? t("1 Quelle", "1 source") : t(`${e.sources} Quellen`, `${e.sources} sources`)}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

function NoReport({ lang, question, why }: { lang: Lang; question: string; why: "no_evidence" | "too_few" }) {
  const t = words(lang);
  return (
    <div className="column">
      <p className="bubble" lang="de">
        {question}
      </p>
      <h2 id="desk-heading" className="report-title" tabIndex={-1}>
        {t("Daraus wird kein Bericht", "There is no report in this")}
      </h2>
      <p>
        {why === "no_evidence"
          ? t("Auf den gelesenen Seiten steht nichts, was Ihre Frage beantwortet.", "The pages that were read say nothing that answers your question.")
          : t("Weniger als drei Tatsachen haben die Prüfung bestanden. Das ist zu wenig für einen Bericht.", "Fewer than three facts passed the check. That is too little for a report.")}{" "}
        {t("Versuchen Sie eine andere Seite oder eine engere Frage.", "Try another page or a narrower question.")}
      </p>
      <div className="actions">
        <button type="button" className="pill primary" onClick={desk.edit}>
          {t("Frage oder Quellen ändern", "Change question or sources")}
        </button>
      </div>
    </div>
  );
}

function JobMenu({ lang, id }: { lang: Lang; id: string }) {
  const t = words(lang);
  const [asking, setAsking] = useState(false);
  return (
    <>
      <DropdownMenu.Root modal={false}>
        <DropdownMenu.Trigger className="icon-button" aria-label={t("Mehr zu diesem Bericht", "More about this report")}>
          <EllipsisVertical aria-hidden />
        </DropdownMenu.Trigger>
        <DropdownMenu.Portal>
          <DropdownMenu.Content className="menu" align="end" sideOffset={4} collisionPadding={8}>
            <DropdownMenu.Item onSelect={desk.edit}>
              <PencilLine aria-hidden />
              {t("Frage oder Quellen ändern", "Change question or sources")}
            </DropdownMenu.Item>
            <DropdownMenu.Item onSelect={() => setAsking(true)}>
              <Trash2 aria-hidden />
              {t("Bericht löschen", "Delete report")}
            </DropdownMenu.Item>
          </DropdownMenu.Content>
        </DropdownMenu.Portal>
      </DropdownMenu.Root>
      <Confirm
        open={asking}
        onOpenChange={setAsking}
        title={t("Diesen Bericht löschen?", "Delete this report?")}
        text={t("Er verschwindet mit seinen Quellen aus diesem Browser. Das lässt sich nicht rückgängig machen.", "It disappears from this browser together with its sources. This cannot be undone.")}
        yes={t("Löschen", "Delete")}
        no={t("Abbrechen", "Cancel")}
        onYes={() => desk.remove(id)}
      />
    </>
  );
}
