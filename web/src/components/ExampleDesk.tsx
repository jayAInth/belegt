"use client";
import { useRouter } from "next/navigation";
import { type ReactNode, useMemo, useState } from "react";
import { jobOf } from "@/lib/desk/items";
import { PER_REPORT } from "@/lib/desk/links";
import { desk, type Form } from "@/lib/desk/store";
import { type Lang, path, words } from "@/lib/lang";
import type { Report } from "@/lib/types";
import { Finished } from "./Finished";
import { Notebook } from "./Notebook";

/** A saved report in the same notebook. Decisions here last until the page is left. */
export function ExampleDesk({ lang, report, note }: { lang: Lang; report: Report; note: ReactNode }) {
  const t = words(lang);
  const router = useRouter();
  const base = useMemo(() => jobOf(report), [report]);
  const [dropped, setDropped] = useState<string[]>([]);
  const [released, setReleased] = useState<{ name: string; at: string }>();
  const [form, setForm] = useState<Form>({ question: "", sources: report.sources.map((s, i) => ({ url: s.url, on: i < PER_REPORT })) });
  return (
    <Notebook
      lang={lang}
      title={report.title}
      job={{ ...base, dropped, released }}
      form={form}
      onForm={setForm}
      onAsk={(f) => {
        desk.start(f);
        router.push(path(lang, "/"));
      }}
      decide={{
        drop: (id) => setDropped([...dropped, id]),
        keep: (id) => setDropped(dropped.filter((d) => d !== id)),
        release: (name) => setReleased({ name, at: new Date().toISOString() }),
        reopen: () => setReleased(undefined),
      }}
      status={
        <>
          <span className="chip example">{t("Beispiel", "Example")}</span>
          {released && <span className="chip released">{t("Freigegeben", "Released")}</span>}
        </>
      }
    >
      {(look) => (
        <div className="panel-body middle-body">
          <Finished lang={lang} job={{ ...base, dropped, released }} look={look} note={note} />
        </div>
      )}
    </Notebook>
  );
}
