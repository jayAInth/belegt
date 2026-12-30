"use client";
import { FileText, Library, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { Job } from "@/lib/desk/run";
import { desk, useDesk } from "@/lib/desk/store";
import { date } from "@/lib/format";
import { type Lang, path, words } from "@/lib/lang";
import { Confirm, IconButton } from "./ui";

/** Reports this browser holds. Nobody else can see them. */
export function OwnReports({ lang }: { lang: Lang }) {
  const t = words(lang);
  const router = useRouter();
  const { job, past } = useDesk();
  const [asking, setAsking] = useState<string>();
  const all = [...(job?.report && !job.empty ? [job] : []), ...past];
  if (!all.length)
    return (
      <div className="nothing inline">
        <Library aria-hidden />
        <p>{t("Noch keine eigenen Berichte. Sie werden nur in diesem Browser aufbewahrt.", "No reports of your own yet. They are kept only in this browser.")}</p>
      </div>
    );
  const open = (j: Job) => {
    if (j.id !== job?.id) desk.open(j.id!);
    router.push(path(lang, "/"));
  };
  return (
    <>
      <ul className="rows table">
        {all.map((j) => (
          <li key={j.id}>
            <button type="button" className="row" onClick={() => open(j)}>
              <FileText aria-hidden />
              <span className="name" lang="de">
                {j.report!.title}
              </span>
              <span className="meta">{j.released ? t("Freigegeben", "Released") : t("Entwurf", "Draft")}</span>
              <span className="meta">{j.report!.sources.length === 1 ? t("1 Quelle", "1 source") : t(`${j.report!.sources.length} Quellen`, `${j.report!.sources.length} sources`)}</span>
              <span className="meta">{date(j.report!.created_at, lang)}</span>
            </button>
            <IconButton label={t(`Löschen: ${j.report!.title}`, `Delete: ${j.report!.title}`)} side="left" onClick={() => setAsking(j.id)}>
              <Trash2 />
            </IconButton>
          </li>
        ))}
      </ul>
      <Confirm
        open={asking !== undefined}
        onOpenChange={(on) => !on && setAsking(undefined)}
        title={t("Diesen Bericht löschen?", "Delete this report?")}
        text={t("Er verschwindet mit seinen Quellen aus diesem Browser. Das lässt sich nicht rückgängig machen.", "It disappears from this browser together with its sources. This cannot be undone.")}
        yes={t("Löschen", "Delete")}
        no={t("Abbrechen", "Cancel")}
        onYes={() => desk.remove(asking!)}
      />
    </>
  );
}
