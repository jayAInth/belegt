"use client";
import type { ReactNode } from "react";
import type { Job } from "@/lib/desk/run";
import { type Lang, words } from "@/lib/lang";
import { released } from "@/lib/report/export";
import { Paper } from "./Release";
import { ReportText } from "./ReportText";
import type { Look } from "./Notebook";

/** A report in the middle panel, as a draft, released or as an example. */
export function Finished({ lang, job, look, note }: { lang: Lang; job: Job; look: Look; note?: ReactNode }) {
  const t = words(lang);
  const report = job.report!;
  const { name, at } = job.released ?? {};
  const final = at ? released(report, job.dropped, { reviewer: name!, at }) : undefined;
  const shown = final ?? report;
  const sentences = shown.sections.reduce((n, s) => n + s.sentences.length, 0) - (final ? 0 : job.dropped.length);
  const unread = job.sheets.filter((s) => s.failed);
  const day = at && new Date(at).toLocaleDateString(lang === "de" ? "de-DE" : "en-GB", { day: "numeric", month: "long", year: "numeric" });
  return (
    <>
      <div className="column">
        <p className="bubble" lang="de">
          {report.question}
        </p>
        <h2 id="desk-heading" className="report-title" tabIndex={-1} lang="de">
          {report.title}
        </h2>
        <p className="meta facts">
          {shown.sources.length === 1 ? t("1 Quelle", "1 source") : t(`${shown.sources.length} Quellen`, `${shown.sources.length} sources`)} · {sentences === 1 ? t("1 Satz", "1 sentence") : t(`${sentences} Sätze`, `${sentences} sentences`)}
          {at && ` · ${t(`freigegeben am ${day}`, `released on ${day}`)}${name ? t(` von ${name}`, ` by ${name}`) : ""}`}
          {unread.length > 0 && ` · ${t("nicht gelesen", "not read")}: ${unread.map((s) => s.url).join(", ")}`}
        </p>
        {note && <p className="note-box">{note}</p>}
        <ReportText lang={lang} report={shown} dropped={final ? [] : job.dropped} look={look} />
      </div>
      <Paper report={final} />
    </>
  );
}
