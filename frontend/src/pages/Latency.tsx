import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, num, when } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Badge, Button, Card, Disclosure, PageHeader, State } from "../components/ui";

type Bench = {
  id: string;
  stage: string;
  batch_size: number;
  concurrency: number;
  cold: boolean;
  n: number;
  created_at?: string;
  mean_ms: number;
  median_ms: number;
  p95_ms: number;
  p99_ms: number;
  max_ms: number;
  tps: number | null;
  failure_rate: number;
};

export function Latency() {
  const { session } = useAuth();
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["benchmarks"], queryFn: () => api<{ items: Bench[]; target_p95_ms: number }>("/api/v1/benchmarks/latency") });
  const run = useMutation({
    mutationFn: () => api("/api/v1/benchmarks/latency", { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["benchmarks"] }),
  });
  const ready = useQuery({ queryKey: ["ready"], queryFn: () => api<{ status: string; redis: string; model_version: string }>("/ready") });
  const httpBars = [1, 10, 50, 100].map((batch) => query.data?.items.find((row) => row.stage === "full_http" && row.concurrency === 1 && row.batch_size === batch)).filter((row): row is Bench => Boolean(row));
  return (
    <div>
      <PageHeader
        title="Latency and health"
        lede="The target is a p95 under 50 ms for a full HTTP score. A p95 inside the target does not mean every payment finishes within 50 ms. p99, the maximum, and a concurrent group are separate measurements."
      />
      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <Card className="p-4 text-sm">
          <p className="text-xs uppercase tracking-wide text-slate-500">API</p>
          <p className="mt-1">{ready.data ? `${ready.data.status} · ${ready.data.model_version}` : "checking"}</p>
          <Badge tone={ready.data?.redis === "ok" ? "stable" : "moderate"}>redis {ready.data?.redis || "unknown"}</Badge>
        </Card>
        <Card className="p-4 text-sm">
          <p className="text-xs uppercase tracking-wide text-slate-500">SLA</p>
          <p className="mt-1">P95 under {query.data?.target_p95_ms ?? 50} ms</p>
          <p className="text-xs text-slate-500">Compare each stage honestly. HTTP numbers are recorded by the benchmark script, not invented here.</p>
        </Card>
        <Card className="p-4 text-sm">
          {session?.role === "ml_engineer" ? (
            <Button type="button" disabled={run.isPending} onClick={() => run.mutate()}>
              {run.isPending ? "Measuring…" : "Run in-process benchmark"}
            </Button>
          ) : (
            <p>An ML engineer can start a new measurement.</p>
          )}
          {run.error && <p role="alert" className="mt-2 text-red-700">{(run.error as Error).message}</p>}
        </Card>
      </div>
      <State loading={query.isLoading} error={query.error as Error | null} empty={!query.isLoading && (query.data?.items.length || 0) === 0}>
        {httpBars.length > 0 && (
          <Card className="mt-4 p-4">
            <h2 className="text-base font-semibold">Latest full HTTP p95</h2>
            <p className="mt-1 text-sm text-slate-600">Each bar is one stored measurement. The mark at 50 ms is the target. A bar can sit left of that mark while its p99, in the history, does not.</p>
            <ul className="mt-4 space-y-3">
              {httpBars.map((row) => (
                <li key={row.id}>
                  <div className="mb-1 flex justify-between text-sm">
                    <span>Batch {row.batch_size} · n {row.n}</span>
                    <span className="tabular">{num(row.p95_ms, 2)} ms</span>
                  </div>
                  <div className="relative h-2 rounded-full bg-mist" role="img" aria-label={`Batch ${row.batch_size} p95 ${num(row.p95_ms, 2)} milliseconds`}>
                    <div className="absolute inset-y-0 left-1/2 w-px bg-slate-400" />
                    <div className="h-2 rounded-full bg-teal" style={{ width: `${Math.min(100, row.p95_ms)}%` }} />
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        )}
        <Disclosure title="Full measurement history">
        <Card className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-mist text-slate-500">
              <tr>
                {["Measured", "Stage", "Batch", "n", "Conc.", "P50", "P95", "P99", "Max", "TPS", "Fail", "vs 50"].map((head) => (
                  <th key={head} className="px-2 py-2 font-medium">{head}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {query.data?.items.map((row) => (
                <tr key={row.id} className="border-t border-line">
                  <td className="px-2 py-2">{when(row.created_at)}</td>
                  <td className="px-2 py-2">{row.stage}{row.cold ? " · cold" : ""}</td>
                  <td className="px-2 py-2">{row.batch_size}</td>
                  <td className="px-2 py-2 tabular">{row.n}</td>
                  <td className="px-2 py-2">{row.concurrency}</td>
                  <td className="px-2 py-2 tabular">{num(row.median_ms, 2)}</td>
                  <td className="px-2 py-2 tabular">{num(row.p95_ms, 2)}</td>
                  <td className="px-2 py-2 tabular">{num(row.p99_ms, 2)}</td>
                  <td className="px-2 py-2 tabular">{num(row.max_ms, 2)}</td>
                  <td className="px-2 py-2 tabular">{num(row.tps, 0)}</td>
                  <td className="px-2 py-2 tabular">{num(row.failure_rate, 2)}</td>
                  <td className="px-2 py-2">{row.p95_ms <= 50 ? "inside" : "outside"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="px-3 py-2 text-xs text-slate-500">Older measurements stay in this table. Use the measured time and n to tell them apart. A P99 above 50 ms can sit next to a P95 that is inside the target. That tail is the measurement. Concurrent rows are the time until the whole group returns, not one request.</p>
        </Card>
        </Disclosure>
      </State>
    </div>
  );
}
