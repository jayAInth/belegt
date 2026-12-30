"use client";
import { CircleCheckBig, FileText, Layers, PanelLeft, PanelRight, Plus } from "lucide-react";
import { type ReactNode, useState } from "react";
import { type Item, itemsOf } from "@/lib/desk/items";
import { PER_REPORT } from "@/lib/desk/links";
import type { Activity, Job } from "@/lib/desk/run";
import type { Entry, Form } from "@/lib/desk/store";
import { type Lang, words } from "@/lib/lang";
import { checksOf, VERDICTS } from "@/lib/report/checks";
import { AddSources } from "./AddSources";
import { Checks, verdictName, VerdictIcon } from "./Checks";
import { Composer } from "./Composer";
import { SourceList, SourceMark } from "./SourceList";
import { SourceView } from "./SourceView";
import { TopBar } from "./TopBar";
import { IconButton } from "./ui";

export type Tab = "sources" | "report" | "checks";
/** What the reader is looking at: a source, a quote in it, a sentence of the report. */
export type View = { job?: string; tab: Tab; source?: string; quote?: string; sentence?: string; from?: Tab; at?: number };
export type Look = {
  view: View;
  /** Opens a source, at a quote if there is one. */
  read: (slot: string, quote?: string, sentence?: string) => void;
  select: (sentence?: string, tab?: Tab) => void;
};
export type Decide = { drop: (id: string) => void; keep: (id: string) => void; release: (name: string) => void; reopen: () => void };

type Props = {
  lang: Lang;
  title: string;
  job?: Job;
  activity?: Activity;
  form: Form;
  onForm: (form: Form) => void;
  onAsk: (form: Form) => void;
  decide: Decide;
  status?: ReactNode;
  menu?: ReactNode;
  /** The middle panel. */
  children: (look: Look, addSource: () => void) => ReactNode;
};

/** Sources on the left, the report in the middle, its checks on the right. On a phone they are three tabs. */
export function Notebook({ lang, title, job, activity, form, onForm, onAsk, decide, status, menu, children }: Props) {
  const t = words(lang);
  const id = job?.id ?? job?.question;
  const [saved, setView] = useState<View>({ tab: "report" });
  const view: View = saved.job === id ? saved : { job: id, tab: "report" };
  const [open, setOpen] = useState({ left: true, right: true, last: "left" });
  const [adding, setAdding] = useState<{ code?: string }>();

  const items = itemsOf(form.sources, job);
  const shown = items.find((i) => i.sheet?.slot === view.source && i.sheet?.found);
  const report = job?.report;
  const groups = report && checksOf(report);
  const total = report ? report.sections.reduce((n, s) => n + s.sentences.length, 0) : 0;
  const ticked = form.sources.filter((s) => s.on).length;

  const show = (side: "left" | "right", on: boolean) => setOpen((o) => ({ ...o, [side]: on, last: on ? side : o.last }));
  const look: Look = {
    view,
    read(slot, quote, sentence) {
      setView({ job: id, tab: "sources", source: slot, quote, sentence: sentence ?? view.sentence, from: view.tab === "sources" ? view.from : view.tab, at: (view.at ?? 0) + 1 });
      show("left", true);
    },
    select: (sentence, tab = view.tab) => setView({ ...view, sentence, tab }),
  };
  const closeSource = () => {
    // Where the reader came from: the number in the text, the row of checks or the row of sources.
    const from = { report: `#sentence-${view.sentence} .cite[aria-current]`, checks: `#check-${view.sentence} .row`, sources: `[data-slot="${view.source}"]` }[view.from ?? "sources"];
    const known = document.querySelector<HTMLElement>(from);
    setView({ ...view, source: undefined, quote: undefined, tab: view.from ?? "sources", from: undefined });
    requestAnimationFrame(() => (known ?? document.querySelector<HTMLElement>(from))?.focus({ preventScroll: true }));
  };
  const setSources = (sources: Entry[]) => onForm({ ...form, sources });
  const tick = (item: Item) =>
    setSources(item.listed ? form.sources.map((s) => (s.url === item.url ? { ...s, on: !s.on } : s)) : [...form.sources, { url: item.url, on: true }]);
  const add = (entries: Omit<Entry, "on">[]) => {
    let free = PER_REPORT - ticked;
    setSources([...form.sources, ...entries.map((e) => ({ ...e, on: free-- > 0 }))]);
    setAdding(undefined);
  };
  const tabs: [Tab, string, typeof Layers][] = [
    ["sources", t("Quellen", "Sources"), Layers],
    ["report", t("Bericht", "Report"), FileText],
    ["checks", t("Prüfung", "Checks"), CircleCheckBig],
  ];

  return (
    <div className="app">
      <TopBar lang={lang} title={title} notebook />
      <nav className="tabs" aria-label={t("Bereiche", "Panels")}>
        {tabs.map(([tab, name, Icon]) => (
          <button key={tab} type="button" aria-current={view.tab === tab || undefined} onClick={() => setView({ ...view, tab })}>
            <Icon aria-hidden />
            {name}
          </button>
        ))}
      </nav>
      <main className="notebook" id="main" tabIndex={-1} data-tab={view.tab} data-left={open.left ? "open" : "closed"} data-right={open.right ? "open" : "closed"} data-last={open.last} data-reading={shown ? true : undefined}>
        <section className="panel left" aria-labelledby="sources-title">
          <div className="strip">
            <IconButton label={t("Quellen ausklappen", "Expand sources")} side="right" onClick={() => show("left", true)}>
              <PanelLeft />
            </IconButton>
            <IconButton label={t("Quelle hinzufügen", "Add source")} side="right" onClick={() => setAdding({})}>
              <Plus />
            </IconButton>
            {items.map((i) => (
              <IconButton key={i.url} label={i.title} side="right" onClick={() => (i.sheet?.found ? look.read(i.sheet.slot) : show("left", true))}>
                <SourceMark item={i} activity={activity} />
              </IconButton>
            ))}
          </div>
          <div className="full">
            {shown ? (
              <SourceView key={shown.url} lang={lang} item={shown} look={look} onClose={closeSource} back={view.from === "report" || view.from === "checks" ? view.from : undefined} />
            ) : (
              <>
                <header className="panel-head">
                  <h2 id="sources-title">{t("Quellen", "Sources")}</h2>
                  <IconButton className="collapse" label={t("Quellen einklappen", "Collapse sources")} onClick={() => show("left", false)}>
                    <PanelLeft />
                  </IconButton>
                </header>
                <SourceList
                  lang={lang}
                  items={items}
                  activity={activity}
                  ticked={ticked}
                  busy={Boolean(activity)}
                  onAdd={() => setAdding({})}
                  onTick={tick}
                  onRemove={(url) => setSources(form.sources.filter((s) => s.url !== url))}
                  look={look}
                />
              </>
            )}
          </div>
        </section>

        <section className="panel middle" aria-labelledby="report-panel">
          <header className="panel-head">
            <h2 id="report-panel">{t("Bericht", "Report")}</h2>
            {status}
            {menu}
          </header>
          {children(look, () => setAdding({}))}
          <Composer lang={lang} form={form} ticked={ticked} busy={Boolean(activity)} started={Boolean(job)} onForm={onForm} onAsk={onAsk} onNoSource={(code) => (code === "no_source" ? setAdding({ code }) : undefined)} />
        </section>

        <section className="panel right" aria-labelledby="checks-title">
          <div className="strip">
            <IconButton label={t("Prüfung ausklappen", "Expand checks")} side="left" onClick={() => show("right", true)}>
              <PanelRight />
            </IconButton>
            {groups &&
              VERDICTS.filter((v) => groups[v].length).map((v) => (
                <IconButton key={v} className="count" label={`${verdictName(lang, v)}: ${groups[v].length}`} side="left" onClick={() => show("right", true)}>
                  <VerdictIcon verdict={v} />
                  <span aria-hidden>{groups[v].length}</span>
                </IconButton>
              ))}
          </div>
          <div className="full">
            <header className="panel-head">
              <h2 id="checks-title">{t("Prüfung", "Checks")}</h2>
              <IconButton className="collapse" label={t("Prüfung einklappen", "Collapse checks")} onClick={() => show("right", false)}>
                <PanelRight />
              </IconButton>
            </header>
            <Checks lang={lang} job={job} groups={groups} total={total} running={Boolean(activity)} look={look} decide={decide} />
          </div>
        </section>
      </main>
      {adding && <AddSources lang={lang} existing={form.sources.map((s) => s.url)} code={adding.code} onAdd={add} onClose={() => setAdding(undefined)} />}
    </div>
  );
}
