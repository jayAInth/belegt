import { FileText } from "lucide-react";
import Link from "next/link";
import { DocPage } from "@/components/DocPage";
import { OwnReports } from "@/components/OwnReports";
import { examples, getRun, studies } from "@/lib/data";
import { date } from "@/lib/format";
import { type Lang, path, words } from "@/lib/lang";
import type { Report } from "@/lib/types";

export function Examples({ lang }: { lang: Lang }) {
  const t = words(lang);
  const rows = (list: { id: string; report: Report }[]) => (
    <ul className="rows table">
      {list.map(({ id, report }) => (
        <li key={id}>
          <Link className="row" href={path(lang, `/examples/${id}`)}>
            <FileText aria-hidden />
            <span className="name" lang="de">
              {report.title}
            </span>
            <span className="meta">{t("Beispiel", "Example")}</span>
            <span className="meta">{report.sources.length === 1 ? t("1 Quelle", "1 source") : t(`${report.sources.length} Quellen`, `${report.sources.length} sources`)}</span>
            <span className="meta">{date(report.created_at, lang)}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
  return (
    <DocPage lang={lang} title={t("Berichte", "Reports")}>
      <h1>{t("Berichte", "Reports")}</h1>
      <h2>{t("Eigene", "Yours")}</h2>
      <OwnReports lang={lang} />
      <h2>{t("Beispiele", "Examples")}</h2>
      <p>
        {t(
          "Gespeicherte Durchgänge dieser App, so wie sie aus der Prüfung kamen. Kein Mensch hat sie nachbearbeitet.",
          "Saved runs of this app, exactly as they came out of the check. No person has edited them. The reports are in German.",
        )}
      </p>
      {rows(examples.map((e) => ({ id: e.id, report: e.saved.report })))}
      <h2>{t("Beispiele aus der Auswertung", "Examples from the evaluation")}</h2>
      <p>
        {t(
          "Diese acht Berichte schrieb die Python-Fassung mit mehreren Rollen, mit einem anderen Modell. Sie gehören zum Vergleich unter ",
          "The Python version with several roles wrote these eight reports, using a different model. They belong to the comparison in ",
        )}
        <Link href={`${path(lang, "/how-it-works")}#comparison`}>{t("So funktioniert es", "How it works")}</Link>.
      </p>
      {rows(studies.map((s) => ({ id: s.id, report: getRun(s.topic, "graph").report })))}
    </DocPage>
  );
}
