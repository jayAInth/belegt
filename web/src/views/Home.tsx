import { Desk } from "@/components/Desk";
import { examples } from "@/lib/data";
import type { Lang } from "@/lib/lang";

export const Home = ({ lang }: { lang: Lang }) => (
  <Desk lang={lang} examples={examples.map((e) => ({ id: e.id, title: e.saved.report.title, sources: e.saved.report.sources.length }))} />
);
