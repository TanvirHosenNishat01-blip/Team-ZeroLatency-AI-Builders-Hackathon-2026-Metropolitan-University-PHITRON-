import { useQuery } from "@tanstack/react-query";
import { api, money, num } from "../lib/api";
import { Badge, Card, State } from "../components/ui";

type Overview = {
  processed_transactions: number;
  flagged_high_or_critical: number;
  analyst_confirmed_fraud: number;
  pending_investigations: number;
  observed_missed_fraud_amount: number | null;
  estimated_avoided_loss_amount: number | null;
  loss_note: string;
  model: { loaded: boolean; version: string | null };
  drift: { status: string; recommendation: string } | null;
  p95_scoring_latency_ms: number | null;
  p95_note: string;
  queue: { admitted: number; cap: number; utilization: number; overflow_today: number; operational_date: string };
  estimated_investigation_hours: number;
  investigation_hours_note: string;
  by_source: Record<string, number>;
  pending_labels: number;
  redis: string;
};

export function Overview() {
  const query = useQuery({ queryKey: ["overview"], queryFn: () => api<Overview>("/api/v1/analytics/overview"), refetchInterval: 5000 });
  const data = query.data;
  return (
    <div>
      <h1 className="font-serif text-3xl">Operations overview</h1>
      <p className="mt-1 max-w-3xl text-sm text-slate-600">Figures come from the API. Benchmark rows are excluded. Simulation traffic is included and labeled by source.</p>
      <State loading={query.isLoading} error={query.error as Error | null}>
        {data && (
          <>
            <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <Stat label="Processed" value={String(data.processed_transactions)} note={Object.entries(data.by_source).map(([key, value]) => `${key} ${value}`).join(" · ") || "no rows"} />
              <Stat label="Flagged high or critical" value={String(data.flagged_high_or_critical)} note="Score at or above the cost threshold" />
              <Stat label="Analyst confirmed fraud" value={String(data.analyst_confirmed_fraud)} note="Investigation status, not a chargeback" />
              <Stat label="Pending investigations" value={String(data.pending_investigations)} note={`${data.pending_labels} labels still pending`} />
              <Stat label="Observed missed amount" value={money(data.observed_missed_fraud_amount)} note="Mature fraud labels scored below the threshold" />
              <Stat label="Estimated avoided loss" value={money(data.estimated_avoided_loss_amount)} note="Estimate, not recovered cash" />
              <Stat label="Queue today" value={`${data.queue.admitted}/${data.queue.cap}`} note={`${data.queue.overflow_today} overflow · ${data.queue.operational_date}`} />
              <Stat label="P95 service latency" value={data.p95_scoring_latency_ms == null ? "—" : `${num(data.p95_scoring_latency_ms, 1)} ms`} note="Stored service time, not the HTTP benchmark" />
            </div>
            <div className="mt-4 grid gap-3 lg:grid-cols-3">
              <Card className="p-4">
                <p className="text-xs uppercase tracking-wide text-slate-500">Model</p>
                <p className="mt-2 font-semibold">{data.model.version || "Not loaded"}</p>
                <Badge tone={data.model.loaded ? "stable" : "critical"}>{data.model.loaded ? "loaded" : "down"}</Badge>
              </Card>
              <Card className="p-4">
                <p className="text-xs uppercase tracking-wide text-slate-500">Drift sentinel</p>
                <p className="mt-2 text-sm">Latest stored status</p>
                <Badge tone={data.drift?.status || "unknown"}>{data.drift?.status || "not computed"}</Badge>
                <p className="mt-2 text-xs text-slate-500">{data.drift?.recommendation || "Open the sentinel to compute PSI and KS."}</p>
              </Card>
              <Card className="p-4">
                <p className="text-xs uppercase tracking-wide text-slate-500">Analyst time</p>
                <p className="mt-2 font-semibold tabular">{num(data.estimated_investigation_hours, 2)} h</p>
                <p className="mt-2 text-xs text-slate-500">{data.investigation_hours_note}</p>
                <p className="mt-2 text-xs text-slate-500">Redis {data.redis}. {data.loss_note}</p>
              </Card>
            </div>
          </>
        )}
      </State>
    </div>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <Card className="p-4">
      <p className="text-xs uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-2 font-serif text-2xl tabular">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{note}</p>
    </Card>
  );
}
