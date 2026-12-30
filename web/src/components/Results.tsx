import { count, percent } from "@/lib/format";
import type { Score, SystemId } from "@/lib/types";

const order: SystemId[] = ["graph", "single", "single_checked"];

export function Results({
  systems,
  labels,
  caption,
}: {
  systems: Record<SystemId, Score>;
  labels: Record<SystemId, string>;
  caption: string;
}) {
  const share = (part: number, whole: number) => (
    <>
      <strong>{percent(part, whole)}</strong> <span className="small">{`${part}/${whole}`}</span>
    </>
  );
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label={caption}>
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">System</th>
            <th scope="col">Facts supported</th>
            <th scope="col">Quotes on page</th>
            <th scope="col">Checklist covered</th>
            <th scope="col">Tokens</th>
            <th scope="col">Model calls</th>
          </tr>
        </thead>
        <tbody>
          {order.map((id) => {
            const s = systems[id];
            return (
              <tr key={id}>
                <th scope="row">{labels[id]}</th>
                <td>{share(s.facts_supported, s.facts)}</td>
                <td>{share(s.citations_valid, s.citations)}</td>
                <td>{share(s.checklist_covered, s.checklist)}</td>
                <td>{count(s.input_tokens + s.output_tokens)}</td>
                <td>{s.model_calls}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
