import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, num } from "../lib/api";
import { useView } from "../lib/view";
import { Card, Disclosure, PageHeader, State } from "../components/ui";

type Alert = { alert_id: string; transaction_id: string; external_id: string | null; score: number };
type Explanation = {
  status: string;
  reason?: string;
  output_space?: string;
  payload?: {
    disclaimer: string;
    margin: number;
    feature_names: string[];
    tree_path_dependent: { base_value: number; values: number[]; reason_codes: { positive: Code[]; negative: Code[] }; reconstruction_abs_error: number };
    interventional: { base_value: number; reason_codes: { positive: Code[]; negative: Code[] }; reconstruction_abs_error: number; background_rows: number };
    comparison: { pearson: number | null; cosine: number | null; output_space: string };
  };
};
type Code = { feature: string; label: string; contribution: number };

export function Explain() {
  const { advanced } = useView();
  const alerts = useQuery({ queryKey: ["alerts", "explain"], queryFn: () => api<{ items: Alert[] }>("/api/v1/alerts?limit=30") });
  const [id, setId] = useState<string | null>(null);
  const chosen = id || alerts.data?.items[0]?.transaction_id || null;
  const explanation = useQuery({
    queryKey: ["explanation", chosen],
    queryFn: () => api<Explanation>(`/api/v1/explanations/${chosen}`),
    enabled: Boolean(chosen),
    refetchInterval: (query) => (query.state.data?.status === "queued" || query.state.data?.status === "running" ? 1500 : false),
  });
  const metrics = useQuery({ queryKey: ["metrics"], queryFn: () => api<{ shap_summary: { global_mean_abs_top: { feature: string; mean_abs_shap: number }[] } }>("/api/v1/models/metrics"), enabled: advanced });
  const payload = explanation.data?.payload;
  const chart = payload
    ? payload.feature_names
        .map((feature, index) => ({ feature, value: payload.tree_path_dependent.values[index] }))
        .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
        .slice(0, 5)
    : [];
  return (
    <div>
      <PageHeader
        title="Why this score moved"
        lede="Explanations are prepared after a case enters the investigation queue. They show which anonymized inputs pushed the score up or down. They do not prove fraud, and they are not causes."
      />
      <State loading={alerts.isLoading} error={(alerts.error || explanation.error) as Error | null} empty={!alerts.isLoading && (alerts.data?.items.length || 0) === 0}>
        <div className="mt-4 flex flex-wrap gap-2">
          {alerts.data?.items.map((alert) => (
            <button key={alert.alert_id} type="button" className="rounded-full border border-line bg-white px-3 py-1 text-xs" onClick={() => setId(alert.transaction_id)}>
              {alert.external_id || alert.transaction_id.slice(0, 8)} · {num(alert.score, 3)}
            </button>
          ))}
        </div>
        {explanation.data && explanation.data.status !== "ready" && (
          <Card className="mt-4 p-4 text-sm" role="status">
            {explanation.data.status === "queued" || explanation.data.status === "running"
              ? "Preparing an explanation for this risk assessment. The score was already returned."
              : explanation.data.reason || `Explanation status: ${explanation.data.status}.`}
          </Card>
        )}
        {payload && (
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <Card className="p-4">
              <p className="text-sm font-semibold">Largest score contributors</p>
              <p className="text-xs text-slate-500">The eight largest movements. Anonymized PCA components are not customer behavior.</p>
              <div className="mt-3 h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chart} layout="vertical" margin={{ left: 24 }}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis type="number" />
                    <YAxis type="category" dataKey="feature" width={90} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#0B1F33" isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card className="p-4 text-sm">
              <p className="font-semibold">Plain-language contributors</p>
              <CodeList title="Raised the model score" codes={payload.tree_path_dependent.reason_codes.positive} />
              <CodeList title="Lowered the model score" codes={payload.tree_path_dependent.reason_codes.negative} />
              <p className="mt-3 text-sm text-slate-700">{payload.disclaimer}</p>
              <div className="mt-3">
                <Disclosure title="Signed values and method comparison">
                  <p>Output space: {payload.comparison.output_space}. Base value {num(payload.tree_path_dependent.base_value, 3)}. Path reconstruction error {payload.tree_path_dependent.reconstruction_abs_error.toExponential(1)}.</p>
                  <p className="mt-2">Agreement with the second method: cosine {num(payload.comparison.cosine, 3)}, Pearson {num(payload.comparison.pearson, 3)}. Background rows {payload.interventional.background_rows}. Second-method reconstruction error {payload.interventional.reconstruction_abs_error.toExponential(1)}.</p>
                </Disclosure>
              </div>
            </Card>
          </div>
        )}
        {advanced && <Card className="mt-4 p-4">
          <p className="text-sm font-semibold">Which inputs matter most overall</p>
          <p className="text-xs text-slate-500">Average size of each input's contribution on a training sample. This is not the explanation for the case above.</p>
          <ul className="mt-2 grid gap-1 text-sm sm:grid-cols-2">
            {metrics.data?.shap_summary.global_mean_abs_top.slice(0, 8).map((row) => (
              <li key={row.feature} className="flex justify-between gap-3 border-b border-line py-1">
                <span>{row.feature}</span>
                <span className="tabular">{num(row.mean_abs_shap, 3)}</span>
              </li>
            ))}
          </ul>
        </Card>}
      </State>
    </div>
  );
}

function CodeList({ title, codes }: { title: string; codes: Code[] }) {
  return (
    <div className="mt-3">
      <p className="text-xs uppercase tracking-wide text-slate-500">{title}</p>
      <ul className="mt-1 space-y-1">
        {codes.slice(0, 5).map((code) => (
          <li key={code.feature} className="flex justify-between gap-3">
            <span>{code.label}</span>
            <span className="tabular">{num(code.contribution, 3)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
