import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, num } from "../lib/api";
import { useView } from "../lib/view";
import { Badge, Card, Disclosure, PageHeader, State } from "../components/ui";

type Row = {
  name: string;
  selected: boolean;
  threshold: number;
  test_pr_auc: number | null;
  test_roc_auc: number | null;
  test_precision: number;
  test_recall: number;
  test_f1: number;
  test_f2: number;
  test_mcc: number | null;
  precision_at_100: number | null;
  recall_at_100: number | null;
  financial_cost: { total_cost: number; fn: number; fp: number; tp: number; tn: number };
  confusion_matrix: { matrix: number[][] };
};
type Metrics = {
  model_version: string;
  threshold: number;
  selection_reason: string;
  training_class_weight: { interaction: string; cost_sensitive_scale_pos_weight: number };
  comparison: Row[];
  curves_test: { pr: { precision: number[]; recall: number[] }; roc: { fpr: number[]; tpr: number[] } };
  calibration_test: { prob_pred: number[]; prob_true: number[] };
  threshold_sweep_validation: { threshold: number; total_cost: number }[];
  threshold_sweep_test_not_used_for_selection: { threshold: number; total_cost: number }[];
};

function sample<T>(rows: T[], max = 48): T[] {
  if (rows.length <= max) return rows;
  const step = (rows.length - 1) / (max - 1);
  return Array.from({ length: max }, (_, index) => rows[Math.round(index * step)]);
}

function axis(value: number) {
  const abs = Math.abs(value);
  if (abs !== 0 && abs < 0.01) return value.toExponential(1);
  return value.toFixed(2);
}

export function Performance() {
  const { advanced } = useView();
  const query = useQuery({ queryKey: ["metrics"], queryFn: () => api<Metrics>("/api/v1/models/metrics") });
  const data = query.data;
  const selected = data?.comparison.find((row) => row.selected);
  return (
    <div>
      <PageHeader
        title="How the active model performed"
        lede="These are chronological test results. They were not used to choose the model or the threshold. A simulation cohort is a different population and is not shown here as the test result."
      />
      <State loading={query.isLoading} error={query.error as Error | null}>
        {data && selected && (
          <>
            <Card className="mt-4 p-4 text-sm">
              <p className="font-semibold">{data.model_version} · threshold {num(data.threshold, 4)}</p>
              <p className="mt-2">{data.selection_reason}</p>
              <p className="mt-2 text-xs text-slate-500">{data.training_class_weight.interaction} Cost-sensitive training weight was {num(data.training_class_weight.cost_sensitive_scale_pos_weight, 1)} and it was not selected.</p>
            </Card>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                ["Test ranking quality", num(selected.test_pr_auc, 3), "Average precision on the chronological test. Primary metric."],
                ["Precision", num(selected.test_precision, 3), "Share of flagged test payments that were fraud."],
                ["Recall", num(selected.test_recall, 3), "Share of test fraud that was flagged."],
                ["Decision cost", String(selected.financial_cost.total_cost), "10 × missed fraud + 1 × extra check, on the test split."],
              ].map(([label, value, note]) => (
                <Card key={label} className="p-4">
                  <p className="text-[13px] font-medium text-slate-500">{label}</p>
                  <p className="mt-2 text-[1.75rem] font-semibold leading-none tabular">{value}</p>
                  <p className="mt-2 text-[13px] leading-5 text-slate-500">{note}</p>
                </Card>
              ))}
            </div>
            {advanced && <div className="mt-4">
              <Disclosure title="Other test metrics">
                <p>ROC-AUC {num(selected.test_roc_auc, 3)} · F1 {num(selected.test_f1, 3)} · F2 {num(selected.test_f2, 3)} · MCC {num(selected.test_mcc, 3)}. Validation chose the threshold. These test figures were not used for that choice. {data.training_class_weight.interaction}</p>
              </Disclosure>
            </div>}
            {!advanced && <p className="mt-4 text-sm text-slate-600">Simple view shows the chronological test summary. Switch to Advanced view for curves, the model comparison, and the confusion matrix. A simulation result is not this test.</p>}
            {advanced && <div className="mt-4 grid gap-4 lg:grid-cols-2">
              <Card className="h-72 p-3">
                <p className="text-sm font-semibold">Test PR-AUC by model</p>
                <ResponsiveContainer width="100%" height="85%">
                  <BarChart layout="vertical" data={data.comparison.map((row) => ({ name: row.name.replaceAll("_", " "), pr: row.test_pr_auc }))} margin={{ left: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis type="number" domain={[0, 1]} tickFormatter={axis} />
                    <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="pr" fill="#0F766E" isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
              <Card className="h-72 p-3">
                <p className="text-sm font-semibold">Test precision-recall</p>
                <ResponsiveContainer width="100%" height="85%">
                  <LineChart data={sample(data.curves_test.pr.recall.map((recall, index) => ({ recall, precision: data.curves_test.pr.precision[index] })))}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="recall" type="number" domain={[0, 1]} tickFormatter={axis} />
                    <YAxis domain={[0, 1]} tickFormatter={axis} />
                    <Tooltip />
                    <Line dataKey="precision" stroke="#0B1F33" dot={false} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>
              </div>}
            {advanced && <>
              <div className="mt-4">
              <Disclosure title="Threshold search and calibration">
              <div className="grid gap-4 lg:grid-cols-2">
              <Card className="h-72 p-3">
                <p className="text-sm font-semibold">Threshold versus cost</p>
                <ResponsiveContainer width="100%" height="85%">
                  <LineChart data={sample(data.threshold_sweep_validation.map((row, index) => ({ threshold: row.threshold, validation: row.total_cost, test: data.threshold_sweep_test_not_used_for_selection[index]?.total_cost })))}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="threshold" type="number" tickFormatter={axis} />
                    <YAxis tickFormatter={axis} />
                    <Tooltip />
                    <Line dataKey="validation" stroke="#0F766E" dot={false} name="Validation (used)" isAnimationActive={false} />
                    <Line dataKey="test" stroke="#B45309" dot={false} name="Test (not used)" isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>
              <Card className="h-72 p-3">
                <p className="text-sm font-semibold">Calibration on the test split</p>
                <ResponsiveContainer width="100%" height="85%">
                  <LineChart data={sample(data.calibration_test.prob_pred.map((pred, index) => ({ pred, observed: data.calibration_test.prob_true[index] })))}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="pred" type="number" tickFormatter={axis} />
                    <YAxis domain={[0, 1]} tickFormatter={axis} />
                    <Tooltip />
                    <Line dataKey="observed" stroke="#0B1F33" dot={false} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>
              </div>
              </Disclosure>
              </div>
            <Card className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[880px] text-left text-sm">
                <thead className="bg-mist text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    {["Model", "PR-AUC", "Precision", "Recall", "Cost", "P@100", "R@100"].map((head) => (
                      <th key={head} className="px-3 py-2 font-medium">{head}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.comparison.map((row) => (
                    <tr key={row.name} className="border-t border-line">
                      <td className="px-3 py-2">{row.name} {row.selected && <Badge tone="stable">selected</Badge>}</td>
                      <td className="px-3 py-2 tabular">{num(row.test_pr_auc, 3)}</td>
                      <td className="px-3 py-2 tabular">{num(row.test_precision, 3)}</td>
                      <td className="px-3 py-2 tabular">{num(row.test_recall, 3)}</td>
                      <td className="px-3 py-2 tabular">{row.financial_cost.total_cost}</td>
                      <td className="px-3 py-2 tabular">{num(row.precision_at_100, 3)}</td>
                      <td className="px-3 py-2 tabular">{num(row.recall_at_100, 3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
            <Card className="mt-4 p-4 text-sm">
              <p className="font-semibold">Confusion matrix, selected operating point, test split</p>
              <p className="mt-2">TN {selected.financial_cost.tn} · FP {selected.financial_cost.fp} · FN {selected.financial_cost.fn} · TP {selected.financial_cost.tp}</p>
            </Card>
            </>}
          </>
        )}
      </State>
    </div>
  );
}
