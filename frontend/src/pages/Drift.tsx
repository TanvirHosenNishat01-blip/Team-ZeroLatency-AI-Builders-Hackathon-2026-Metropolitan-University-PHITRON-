import { useQuery } from "@tanstack/react-query";
import { api, num, when } from "../lib/api";
import { driftAction, driftHeadline } from "../lib/language";
import { useView } from "../lib/view";
import { Badge, Card, Disclosure, PageHeader, State } from "../components/ui";

type Drift = {
  statement: string;
  recommendation: string;
  concept_drift_confirmed: boolean;
  auto_replace: boolean;
  unlabeled_shift_suspected: boolean;
  conditional_degradation_flag: boolean;
  tier1: {
    status: string;
    features: { feature: string; psi: number | null; psi_band: string; ks_statistic: number | null; ks_pvalue: number | null; ks_p_adjusted: number | null; ks_flagged: boolean }[];
    score_psi: number | null;
    score_psi_band: string;
    score_ks: number | null;
    score_ks_pvalue: number | null;
    reason?: string;
  };
  tier2: {
    pending_count: number;
    mature_count: number;
    cohort_source: string;
    degradation: boolean;
    note: string;
    reference_basis: string;
    metrics: { pr_auc: number | null; recall: number | null; financial_cost: { total_cost: number } } | null;
  };
};

export function Drift() {
  const { advanced } = useView();
  const query = useQuery({ queryKey: ["drift"], queryFn: () => api<Drift>("/api/v1/drift/status"), refetchInterval: 15000 });
  const history = useQuery({ queryKey: ["drift-history"], queryFn: () => api<{ items: { id: string; status: string; recommendation: string; created_at: string }[] }>("/api/v1/drift/history") });
  const data = query.data;
  return (
    <div>
      <PageHeader
        title="Have the patterns changed?"
        lede="A change in the mix of transactions is not the same as a change in fraud behavior. The model stays in place until a person approves a replacement."
      />
      <State loading={query.isLoading} error={query.error as Error | null}>
        {data && (
          <>
            <Card className="mt-4 p-4">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={data.tier1.status}>{data.tier1.status}</Badge>
                <span className="text-sm font-medium">{driftAction(data.recommendation)}</span>
              </div>
              <p className="mt-3 text-base text-ink">{driftHeadline(data.tier1.status)}</p>
              <p className="mt-2 text-sm text-slate-700">{data.concept_drift_confirmed ? "A change in fraud behavior is confirmed." : "No confirmed change in fraud behavior yet."}</p>
              <p className="mt-1 text-sm text-slate-600">{data.auto_replace ? "Automatic replacement is on." : "Automatic replacement is off."}</p>
            </Card>
            <div className="mt-4 grid gap-3 md:grid-cols-3">
              <Card className="p-4 text-sm">
                <h2 className="font-semibold">Distribution shift</h2>
                <p className="mt-2">{data.unlabeled_shift_suspected ? "The recent payments do not match the reference mix." : "The recent payments are close to the reference mix."}</p>
                <p className="mt-2 text-slate-600">Pattern score {num(data.tier1.score_psi, 3)} ({data.tier1.score_psi_band || "unknown"}).</p>
              </Card>
              <Card className="p-4 text-sm">
                <h2 className="font-semibold">Delayed-label performance</h2>
                <p className="mt-2">{data.tier2.mature_count} labels are old enough to use. {data.tier2.pending_count} are still waiting and are not treated as legitimate.</p>
                <p className="mt-2">{data.tier2.degradation ? "Mature labels show weaker performance than the reference." : "Mature labels do not show the degradation rule."}</p>
                {data.tier2.metrics && <p className="mt-2 text-slate-600">This cohort, not the chronological test: PR-AUC {num(data.tier2.metrics.pr_auc, 3)}, cost {data.tier2.metrics.financial_cost.total_cost}.</p>}
              </Card>
              <Card className="p-4 text-sm">
                <h2 className="font-semibold">Conditional drift evidence</h2>
                <p className="mt-2">{data.conditional_degradation_flag ? "Mature outcomes also moved." : "There is not enough evidence of a change in fraud behavior."}</p>
                <p className="mt-2 text-slate-600">{data.tier2.note}</p>
              </Card>
            </div>
            {advanced && <div className="mt-4">
              <Disclosure title="Statistical detail: PSI, KS, and thresholds">
                <p>Score KS {num(data.tier1.score_ks, 3)}, p-value {num(data.tier1.score_ks_pvalue, 4)}. {data.tier1.reason}</p>
                <p className="mt-2">Cohort source: {data.tier2.cohort_source}. {data.tier2.reference_basis}</p>
                {data.statement && <p className="mt-2">{data.statement}</p>}
              </Disclosure>
            </div>}
            {advanced && <div className="mt-4">
            <Disclosure title="Feature-by-feature pattern table">
              <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="bg-mist text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    {["Feature", "PSI", "Band", "KS", "p", "BH p", "Flag"].map((head) => (
                      <th key={head} className="px-3 py-2 font-medium">{head}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.tier1.features.map((row) => (
                    <tr key={row.feature} className="border-t border-line">
                      <td className="px-3 py-2">{row.feature}</td>
                      <td className="px-3 py-2 tabular">{num(row.psi, 3)}</td>
                      <td className="px-3 py-2"><Badge tone={row.psi_band}>{row.psi_band}</Badge></td>
                      <td className="px-3 py-2 tabular">{num(row.ks_statistic, 3)}</td>
                      <td className="px-3 py-2 tabular">{num(row.ks_pvalue, 4)}</td>
                      <td className="px-3 py-2 tabular">{num(row.ks_p_adjusted, 4)}</td>
                      <td className="px-3 py-2">{row.ks_flagged ? "yes" : "no"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              </div>
            </Disclosure>
            </div>}
            <Card className="mt-4 p-4">
              <p className="text-sm font-semibold">History</p>
              <ul className="mt-2 space-y-1 text-sm">
                {history.data?.items.slice(0, 8).map((item) => (
                  <li key={item.id}>{when(item.created_at)} · {item.status} · {item.recommendation}</li>
                ))}
              </ul>
            </Card>
          </>
        )}
      </State>
    </div>
  );
}
