"use client";
import { useState } from "react";
import { citationKey, numberCitations } from "@/lib/format";
import { type Lang, words } from "@/lib/lang";
import { facts, METHOD, origin, references } from "@/lib/report/export";
import type { Report } from "@/lib/types";
import { Modal } from "./ui";

export function Release({ lang, left, total, onRelease, onClose }: { lang: Lang; left: number; total: number; onRelease: (name: string) => void; onClose: () => void }) {
  const t = words(lang);
  const [name, setName] = useState("");
  return (
    <Modal open onOpenChange={(open) => !open && onClose()} title={t("Bericht freigeben", "Release report")} close={t("Schließen", "Close")}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onClose();
          onRelease(name.trim());
        }}
      >
        <p>
          {left === total ? t(`Alle ${total} Sätze bleiben im Bericht.`, `All ${total} sentences stay in the report.`) : t(`${left} von ${total} Sätzen bleiben im Bericht.`, `${left} of ${total} sentences stay in the report.`)}{" "}
          {t("Mit der Freigabe bestätigen Sie, dass Sie die Sätze mit ihren Zitaten verglichen haben. Danach können Sie den Bericht kopieren, laden und drucken.", "By releasing it you confirm that you compared the sentences with their quotes. Then you can copy, download and print the report.")}
        </p>
        <label htmlFor="name">{t("Ihr Name im Bericht (freiwillig)", "Your name in the report (optional)")}</label>
        <input id="name" value={name} maxLength={100} autoComplete="name" onChange={(e) => setName(e.target.value)} />
        <div className="modal-foot">
          <button type="button" className="pill" onClick={onClose}>
            {t("Abbrechen", "Cancel")}
          </button>
          <button type="submit" className="pill primary">
            {t("Freigeben", "Release")}
          </button>
        </div>
      </form>
    </Modal>
  );
}

/** What the printer gets: the released report with its quotes, and nothing of the app around it. */
export function Paper({ report }: { report?: Report }) {
  if (!report) return <p className="paper">Dieser Bericht ist noch nicht freigegeben. Geben Sie ihn frei, dann können Sie ihn drucken.</p>;
  const numbers = numberCitations(report);
  return (
    <article className="paper" lang="de">
      <h1>{report.title}</h1>
      <ul>
        {facts(report).map((f) => (
          <li key={f}>{f}</li>
        ))}
      </ul>
      {report.sections.map((section, i) => (
        <section key={i}>
          <h2>{section.heading}</h2>
          <p>
            {section.sentences.map((s) => (
              <span key={s.id}>
                {s.kind === "assessment" ? <em>Einschätzung: {s.text}</em> : s.text}
                {[...new Set(s.citations.map((c) => numbers.get(citationKey(c))!))].map((n) => (
                  <sup key={n}> {n}</sup>
                ))}{" "}
              </span>
            ))}
          </p>
        </section>
      ))}
      <h2>Belege</h2>
      <ol>
        {references(report).map((r) => (
          <li key={r.number}>
            „{r.quote}“ {r.source.publisher}: {r.source.title}, {r.source.url}, {origin(r.source)}
          </li>
        ))}
      </ol>
      <p>{METHOD}</p>
    </article>
  );
}
