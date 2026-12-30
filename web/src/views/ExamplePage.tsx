import { ExampleDesk } from "@/components/ExampleDesk";
import { examples, getRun, studies } from "@/lib/data";
import { date } from "@/lib/format";
import { type Lang, words } from "@/lib/lang";

export const exampleIds = () => [...examples, ...studies].map(({ id }) => ({ id }));

export function findExample(id: string) {
  const mine = examples.find((e) => e.id === id);
  if (mine) return { report: mine.saved.report, saved: mine.saved, topic: undefined };
  const topic = studies.find((s) => s.id === id)!.topic;
  return { report: getRun(topic, "graph").report, saved: undefined, topic };
}

export function ExamplePage({ lang, id }: { lang: Lang; id: string }) {
  const t = words(lang);
  const { report, saved } = findExample(id);
  const model = report.model.split("/").at(-1);
  const day = date(report.created_at, lang);
  const note = saved
    ? t(`Gespeicherter Durchgang vom ${day}, geschrieben von ${model}, nicht von einem Menschen geprüft.`, `Saved run of ${day}, written by ${model}, not checked by a person.`)
    : t(`Gespeicherter Durchgang der Python-Fassung vom ${day}, geschrieben von ${model}, nicht von einem Menschen geprüft.`, `Saved run of the Python version of ${day}, written by ${model}, not checked by a person.`);
  return <ExampleDesk lang={lang} report={report} note={note} />;
}
