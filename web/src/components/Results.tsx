import { count, percent } from "@/lib/format";
import { type Lang, words } from "@/lib/lang";
import type { Score, SystemId } from "@/lib/types";

const order: SystemId[] = ["graph", "single", "single_checked"];

export function Results({ lang, systems, caption }: { lang: Lang; systems: Record<SystemId, Score>; caption: string }) {
  const t = words(lang);
  const labels: Record<SystemId, string> = {
    graph: t("Mehrere Schritte mit vier Rollen", "Multi-step graph"),
    single: t("Ein einziger Aufruf", "Single agent"),
    single_checked: t("Ein Aufruf und Prüfung im Code", "Single agent + code checks"),
  };
  const heads = [
    t("Tatsachen gestützt", "Facts supported"),
    t("Zitate auf der Seite", "Quotes on page"),
    t("Checkliste erfüllt", "Checklist covered"),
    "Tokens",
  ];
  const share = (part: number, whole: number) => (
    <>
      {percent(part, whole)} <span className="small">{`${part}/${whole}`}</span>
    </>
  );
  return (
    <table>
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th scope="col">System</th>
          {heads.map((h) => (
            <th scope="col" key={h}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {order.map((id) => {
          const s = systems[id];
          return (
            <tr key={id}>
              <th scope="row">{labels[id]}</th>
              <td data-label={heads[0]}>{share(s.facts_supported, s.facts)}</td>
              <td data-label={heads[1]}>{share(s.citations_valid, s.citations)}</td>
              <td data-label={heads[2]}>{share(s.checklist_covered, s.checklist)}</td>
              <td data-label={heads[3]}>{count(s.input_tokens + s.output_tokens, lang)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
