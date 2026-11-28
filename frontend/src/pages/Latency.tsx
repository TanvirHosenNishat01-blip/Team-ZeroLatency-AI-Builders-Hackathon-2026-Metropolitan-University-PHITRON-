import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, num } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Badge, Button, Card, State } from "../components/ui";

type Bench = {
  id: string;
  stage: string;
  batch_size: number;
  concurrency: number;
  cold: boolean;
  n: number;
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
  return (
    <div>
      <h1 className="font-serif text-3xl">Latency and health</h1>
      <p className="mt-1 max-w-3xl text-sm text-slate-600">Target: P95 end-to-end scoring under 50 ms. Rows below are measured. A miss stays a miss. TreeSHAP is not included in these scoring stages.</p>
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
        <Card className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[860px] text-left text-sm">
            <thead className="bg-mist text-xs uppercase tracking-wide text-slate-500">
              <tr>
                {["Stage", "Batch", "Conc.", "P50", "P95", "P99", "Max", "TPS", "Fail", "Versus 50 ms"].map((head) => (
                  <th key={head} className="px-3 py-2 font-medium">{head}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {query.data?.items.map((row) => (
                <tr key={row.id} className="border-t border-line">
                  <td className="px-3 py-2">{row.stage}{row.cold ? " · cold" : ""}</td>
                  <td className="px-3 py-2">{row.batch_size}</td>
                  <td className="px-3 py-2">{row.concurrency}</td>
                  <td className="px-3 py-2 tabular">{num(row.median_ms, 2)}</td>
                  <td className="px-3 py-2 tabular">{num(row.p95_ms, 2)}</td>
                  <td className="px-3 py-2 tabular">{num(row.p99_ms, 2)}</td>
                  <td className="px-3 py-2 tabular">{num(row.max_ms, 2)}</td>
                  <td className="px-3 py-2 tabular">{num(row.tps, 0)}</td>
                  <td className="px-3 py-2 tabular">{num(row.failure_rate, 2)}</td>
                  <td className="px-3 py-2">{row.p95_ms <= 50 ? "inside" : "outside"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </State>
    </div>
  );
}
