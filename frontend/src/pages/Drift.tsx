import { useQuery } from "@tanstack/react-query";
import { api, num, when } from "../lib/api";
import { Badge, Card, State } from "../components/ui";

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
  const query = useQuery({ queryKey: ["drift"], queryFn: () => api<Drift>("/api/v1/drift/status"), refetchInterval: 15000 });
  const history = useQuery({ queryKey: ["drift-history"], queryFn: () => api<{ items: { id: string; status: string; recommendation: string; created_at: string }[] }>("/api/v1/drift/history") });
  const data = query.data;
  return (
    <div>
      <h1 className="font-serif text-3xl">Two-tier drift sentinel</h1>
      <p className="mt-1 max-w-3xl text-sm text-slate-600">Tier 1 is unlabeled shift (PSI and KS). Tier 2 uses mature labels only. Neither tier confirms concept drift, and neither replaces the champion.</p>
      <State loading={query.isLoading} error={query.error as Error | null}>
        {data && (
          <>
            <Card className="mt-4 p-4">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={data.tier1.status}>{data.tier1.status}</Badge>
                <span className="text-sm">Recommendation: {data.recommendation}</span>
              </div>
              <p className="mt-3 text-sm">{data.statement}</p>
              <p className="mt-2 text-xs text-slate-500">
                Concept drift confirmed: {String(data.concept_drift_confirmed)}. Auto-replace: {String(data.auto_replace)}. Unlabeled shift suspected: {String(data.unlabeled_shift_suspected)}. Mature-cohort degradation flag: {String(data.conditional_degradation_flag)}.
              </p>
              {data.tier1.reason && <p className="mt-2 text-sm text-slate-600">{data.tier1.reason}</p>}
            </Card>
            <div className="mt-4 grid gap-3 md:grid-cols-3">
              <Card className="p-4 text-sm">
                <p className="text-xs uppercase tracking-wide text-slate-500">Score PSI</p>
                <p className="mt-1 font-serif text-2xl tabular">{num(data.tier1.score_psi, 3)}</p>
                <Badge tone={data.tier1.score_psi_band || "unknown"}>{data.tier1.score_psi_band || "unknown"}</Badge>
              </Card>
              <Card className="p-4 text-sm">
                <p className="text-xs uppercase tracking-wide text-slate-500">Score KS</p>
                <p className="mt-1 tabular">statistic {num(data.tier1.score_ks, 3)}</p>
                <p className="text-xs text-slate-500">p-value {num(data.tier1.score_ks_pvalue, 4)}</p>
              </Card>
              <Card className="p-4 text-sm">
                <p className="text-xs uppercase tracking-wide text-slate-500">Mature labels</p>
                <p className="mt-1">{data.tier2.mature_count} mature · {data.tier2.pending_count} pending</p>
                <p className="text-xs text-slate-500">Source: {data.tier2.cohort_source}. Pending labels are not legitimate. {data.tier2.note}</p>
                {data.tier2.metrics && <p className="mt-2">PR-AUC {num(data.tier2.metrics.pr_auc, 3)} · recall {num(data.tier2.metrics.recall, 3)} · cost {data.tier2.metrics.financial_cost.total_cost}</p>}
                <p className="mt-1 text-xs text-slate-500">{data.tier2.reference_basis}</p>
              </Card>
            </div>
            <Card className="mt-4 overflow-x-auto">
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
            </Card>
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
