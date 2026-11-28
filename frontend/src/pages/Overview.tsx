import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, money, num } from "../lib/api";
import { useAuth } from "../lib/auth";
import { driftAction, driftHeadline } from "../lib/language";
import { Badge, Card, Disclosure, Kpi, PageHeader, State } from "../components/ui";

type Preview = { transaction_id: string; external_id: string | null; amount: number; fraud_score: number; risk_level: string; recommendation: string };

type OverviewData = {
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

const NEXT: Record<string, { href: string; label: string; detail: string }[]> = {
  payment_ops: [
    { href: "/monitor", label: "Live transactions", detail: "See the latest scores and recommendations." },
    { href: "/investigations", label: "Investigations", detail: "Read the cases that were admitted today." },
    { href: "/simulation", label: "Simulation lab", detail: "Run a labeled demo without changing the model." },
  ],
  fraud_analyst: [
    { href: "/investigations", label: "Investigations", detail: "Work the queue, starting with the highest scores." },
    { href: "/explain", label: "Explanations", detail: "Read why a case was flagged. Attribution is not proof." },
    { href: "/monitor", label: "Live transactions", detail: "Watch new scores as they arrive." },
  ],
  ml_engineer: [
    { href: "/drift", label: "Drift monitor", detail: "Check whether patterns changed, and whether labels confirm it." },
    { href: "/performance", label: "Model performance", detail: "Review the chronological test result for the active model." },
    { href: "/governance", label: "Governance", detail: "A model changes only after a person approves it." },
  ],
};

export function Overview() {
  const { session } = useAuth();
  const query = useQuery({ queryKey: ["overview"], queryFn: () => api<OverviewData>("/api/v1/analytics/overview"), refetchInterval: 15000 });
  const recent = useQuery({ queryKey: ["transactions", "preview"], queryFn: () => api<{ items?: Preview[] }>("/api/v1/transactions?limit=5") });
  const data = query.data;
  const role = session?.role || "payment_ops";
  const sources = data ? Object.entries(data.by_source) : [];
  const sourceMax = Math.max(1, ...sources.map(([, value]) => value));
  return (
    <div>
      <PageHeader
        eyebrow="Today"
        title="Overview"
        lede="Scores come from the loaded model. A high score is a review signal, not confirmed fraud. Benchmark rows are left out of these figures."
      />
      <State loading={query.isLoading} error={query.error as Error | null} onRetry={() => query.refetch()}>
        {data && (
          <>
            <div className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <Kpi icon={<Dot />} label="Transactions processed" value={String(data.processed_transactions)} note="Live and simulated payments scored so far." />
              <Kpi icon={<Dot />} label="Flagged for investigation" value={String(data.flagged_high_or_critical)} note="High or critical scores. Not confirmed fraud." />
              <Kpi icon={<Dot />} label="Investigation capacity today" value={`${data.queue.admitted}/${data.queue.cap}`} note={data.queue.overflow_today ? `${data.queue.overflow_today} more were recorded past the daily limit.` : "No payments are waiting past today's limit."} />
              <Kpi icon={<Dot />} label="Scoring latency" value={data.p95_scoring_latency_ms == null ? "—" : `${num(data.p95_scoring_latency_ms, 1)} ms`} note="Recent service time. Open Latency and health for the HTTP benchmark." />
            </div>
            <div className="mt-4 grid gap-3 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
              <Card className="p-4">
                <h2 className="text-base font-semibold text-ink">Where the scored payments came from</h2>
                <p className="mt-1 text-sm text-slate-600">Each bar is a real source count. Simulation traffic stays labeled as simulation.</p>
                {sources.length === 0 ? (
                  <p className="mt-4 text-sm text-slate-600">No transactions have been processed yet. Start a simulation to view live activity.</p>
                ) : (
                  <ul className="mt-4 space-y-3">
                    {sources.map(([key, value]) => (
                      <li key={key}>
                        <p className="mb-1 text-sm capitalize">{key} · {value}</p>
                        <div className="h-2 rounded-full bg-mist" role="img" aria-label={`${key} ${value}`}>
                          <div className="h-2 rounded-full bg-teal" style={{ width: `${Math.max(4, (value / sourceMax) * 100)}%` }} />
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
              <Card className="p-4 text-sm">
                <h2 className="text-base font-semibold text-ink">System health</h2>
                <p className="mt-3 font-semibold">{data.model.version || "Not loaded"}</p>
                <Badge tone={data.model.loaded ? "stable" : "critical"}>{data.model.loaded ? "Model is loaded" : "Model is down"}</Badge>
                <p className="mt-3">{data.drift ? driftHeadline(data.drift.status) : "Pattern monitoring has not been computed yet."}</p>
                <p className="mt-1 text-slate-600">{data.drift ? driftAction(data.drift.recommendation) : "An ML engineer can open the drift monitor."}</p>
                <p className="mt-3 text-slate-600">Explanation worker: {data.redis === "ok" ? "ready" : "unavailable, queued explanations stay stored"}.</p>
              </Card>
            </div>
            <Card className="mt-4 p-4">
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-base font-semibold text-ink">Needs attention</h2>
                <Link className="text-sm font-semibold text-teal" to="/investigations">View all</Link>
              </div>
              <ul className="mt-3 space-y-2 text-sm leading-relaxed text-slate-700">
                <li>{data.queue.admitted} of {data.queue.cap} investigation slots are currently in use.</li>
                <li>{data.drift ? driftHeadline(data.drift.status) : "Pattern monitoring has not been computed yet."} {data.drift ? driftAction(data.drift.recommendation) : ""}</li>
                {!data.model.loaded && <li>The scoring model is not loaded.</li>}
              </ul>
              <h3 className="mt-4 text-sm font-semibold text-ink">Latest scored payments</h3>
              {(recent.data?.items || []).length === 0 ? (
                <p className="mt-2 text-sm text-slate-600">No recent payments to preview.</p>
              ) : (
                <ul className="mt-2 divide-y divide-line text-sm">
                  {(recent.data?.items || []).slice(0, 5).map((row) => (
                    <li key={row.transaction_id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                      <span className="font-medium">{row.external_id || row.transaction_id.slice(0, 8)}</span>
                      <span className="tabular text-slate-600">{num(row.amount, 2)} · score {num(row.fraud_score, 3)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <section className="mt-4">
              <h2 className="text-base font-semibold text-ink">What to do next</h2>
              <div className="mt-3 grid gap-3 md:grid-cols-3">
                {(NEXT[role] || NEXT.payment_ops).map((item) => (
                  <Card key={item.href} className="p-4">
                    <Link className="font-semibold text-teal" to={item.href}>{item.label}</Link>
                    <p className="mt-1 text-sm text-slate-600">{item.detail}</p>
                  </Card>
                ))}
              </div>
            </section>
            <div className="mt-4">
              <Disclosure title="More operating figures">
                <ul className="space-y-2 text-slate-700">
                  <li>Analyst-marked fraud: {data.analyst_confirmed_fraud}. That status is not a chargeback.</li>
                  <li>Open investigations: {data.pending_investigations}. Labels still waiting to mature: {data.pending_labels}.</li>
                  <li>Observed missed amount: {money(data.observed_missed_fraud_amount)}. Mature fraud labels that scored below the threshold.</li>
                  <li>Estimated avoided loss: {money(data.estimated_avoided_loss_amount)}. {data.loss_note}</li>
                  <li>Estimated investigation time: {num(data.estimated_investigation_hours, 2)} h. {data.investigation_hours_note}</li>
                  <li>{data.p95_note}</li>
                </ul>
              </Disclosure>
            </div>
          </>
        )}
      </State>
    </div>
  );
}

function Dot() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <circle cx="8" cy="8" r="5" />
    </svg>
  );
}
