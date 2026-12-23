import type { ApiTestResult } from "../../lib/executionApi";
import { Badge } from "../../components/ui";

type Attempt = Pick<
  ApiTestResult,
  "test_case_id" | "test_case_code" | "status" | "duration_ms" | "actual_output"
>;

export function BrowserComparison({ results }: { results: Attempt[] }) {
  const engines = new Set<string>();
  const rows = new Map<string, Map<string, Attempt>>();
  for (const result of results) {
    const engine = result.actual_output?.browser;
    if (typeof engine !== "string" || !result.test_case_id) continue;
    engines.add(engine);
    const attempts = rows.get(result.test_case_id) ?? new Map<string, Attempt>();
    attempts.set(engine, result);
    rows.set(result.test_case_id, attempts);
  }
  if (engines.size < 2) return null;
  return (
    <div className="overflow-x-auto rounded-md border border-border">
      <table className="w-full whitespace-nowrap text-left text-xs tabular-nums text-text-secondary">
        <caption className="p-2 text-left font-medium text-text">Browser comparison</caption>
        <thead className="bg-surface">
          <tr>
            <th className="p-2">Test case</th>
            {Array.from(engines, (engine) => (
              <th key={engine} className="p-2">
                {engine}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Array.from(rows, ([id, attempts]) => (
            <tr key={id} className="border-t border-border">
              <th className="p-2 font-mono">
                {Array.from(attempts.values())[0].test_case_code ?? id}
              </th>
              {Array.from(engines, (engine) => {
                const r = attempts.get(engine);
                const profile = r?.actual_output?.profile as
                  { width: number; height: number } | undefined;
                return (
                  <td key={engine} className="p-2">
                    {r ? (
                      <>
                        <Badge
                          tone={
                            r.status === "passed"
                              ? "pass"
                              : r.status === "skipped"
                                ? "neutral"
                                : "fail"
                          }
                        >
                          {r.status}
                        </Badge>{" "}
                        {r.duration_ms} ms
                        {profile && (
                          <div className="mt-1 text-[11px] text-text-muted">
                            {profile.width} x {profile.height} px
                          </div>
                        )}
                      </>
                    ) : (
                      "No result"
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
