import { useQuery } from "@tanstack/react-query";
import { api, num } from "../lib/api";
import { Card, Disclosure, PageHeader, State } from "../components/ui";

type Metrics = {
  model_version: string;
  threshold: number;
  selection_reason: string;
  test_metrics: { pr_auc: number; precision: number; recall: number; financial_cost: { total_cost: number; fn: number; fp: number } };
  conventional_0_5_test_metrics: { financial_cost: { total_cost: number } };
  validation_metrics: { pr_auc: number; financial_cost: { total_cost: number } };
  shap_summary: { mean_cosine: number; max_path_reconstruction_abs_error: number; rows_compared: number };
  dataset: { name: string; sha256: string; split: { bounds: Record<string, { rows: number; fraud: number }> } };
};

export function Research() {
  const query = useQuery({ queryKey: ["metrics"], queryFn: () => api<Metrics>("/api/v1/models/metrics") });
  const data = query.data;
  return (
    <div className="max-w-5xl">
      <PageHeader
        title="Research and methodology"
        lede="FraudPulse scores a rare event, keeps explanations off the scoring path, and separates a change in transaction patterns from a confirmed change in fraud behavior. The figures below are the measured benchmark, not a target."
      />
      <div className="mt-6 grid gap-3 sm:grid-cols-2">
        {[
          ["Cost-sensitive decisions", "The operating cost is 10 for a missed fraud and 1 for an extra check. That ratio chooses the threshold on validation only."],
          ["Low-latency scoring", "The score is returned before an explanation is built. The measured HTTP p95 for a batch of 100 is 27.96 ms."],
          ["Explanations for investigators", "Only queued cases get an explanation. Attribution is not proof of fraud."],
          ["Two-tier drift watch", "A change in the mix of payments is reported separately from a confirmed change in fraud behavior."],
        ].map(([title, body]) => (
          <Card key={title} className="p-4">
            <h2 className="text-base font-semibold text-ink">{title}</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">{body}</p>
          </Card>
        ))}
      </div>
      <Card className="mt-4 p-4 text-sm">
        <h2 className="text-base font-semibold">How a payment moves through</h2>
        <ol className="mt-3 grid gap-2 sm:grid-cols-4">
          {["Score", "Decide", "Queue if needed", "Explain after"].map((step, index) => (
            <li key={step} className="rounded-lg bg-mist px-3 py-2"><span className="tabular text-teal">{index + 1}.</span> {step}</li>
          ))}
        </ol>
      </Card>
      <State loading={query.isLoading} error={query.error as Error | null}>
        {data && (
          <Card className="mt-4 p-4 text-sm leading-6">
            <p>Dataset: {data.dataset.name}. SHA-256 {data.dataset.sha256.slice(0, 16)}… Chronological holdout. Train fraud {data.dataset.split.bounds.train.fraud}/{data.dataset.split.bounds.train.rows}, validation {data.dataset.split.bounds.val.fraud}/{data.dataset.split.bounds.val.rows}, test {data.dataset.split.bounds.test.fraud}/{data.dataset.split.bounds.test.rows}.</p>
            <p className="mt-2">{data.selection_reason}</p>
            <p className="mt-2">Selected test PR-AUC {num(data.test_metrics.pr_auc, 3)}, precision {num(data.test_metrics.precision, 3)}, recall {num(data.test_metrics.recall, 3)}. Test decision cost at the validation threshold {data.test_metrics.financial_cost.total_cost} (FN {data.test_metrics.financial_cost.fn}, FP {data.test_metrics.financial_cost.fp}), versus {data.conventional_0_5_test_metrics.financial_cost.total_cost} at 0.5. Validation PR-AUC {num(data.validation_metrics.pr_auc, 3)}, validation cost {data.validation_metrics.financial_cost.total_cost}.</p>
            <p className="mt-2">TreeSHAP on {data.shap_summary.rows_compared} background rows: mean cosine between path-dependent and interventional attributions {num(data.shap_summary.mean_cosine, 3)}. Largest path reconstruction error {data.shap_summary.max_path_reconstruction_abs_error.toExponential(1)}.</p>
          </Card>
        )}
      </State>
      <section className="mt-6 space-y-3 text-sm leading-6 text-slate-800">
        <Disclosure title="Problem">
          <p>Card fraud in this public file is rare. A model that looks accurate by catching the common legitimate class can still miss the cases that matter. The operating question is how many frauds are missed and how many legitimate payments are sent for review.</p>
        </Disclosure>
        <Disclosure title="Proposed solution">
          <p>Score each payment with a gradient-boosted model, admit only the higher-risk scores to a capped investigation queue, and explain those cases after the score has already been returned.</p>
        </Disclosure>
        <Disclosure title="Four ideas the demo is built around">
          <ol className="list-decimal space-y-1 pl-5">
            <li>Choose the decision threshold on validation cost, not on the test set.</li>
            <li>Keep explanations off the scoring path.</li>
            <li>Cap the investigation queue at 100 and keep overflow separately.</li>
            <li>Treat a pattern shift and a confirmed change in fraud behavior as different claims.</li>
          </ol>
        </Disclosure>
        <Disclosure title="How a score moves through the system">
          <p>The request builds features, scores the model, and writes the decision. It does not compute an explanation. High and critical scores enter the queue until the daily counter reaches 100. Overflow is stored and does not evict an open case. Explanations use two TreeSHAP methods in log-odds space. V1–V28 stay labeled as anonymized components. Training class weights are not the 10:1 operating cost. The selected model uses a class weight of 1. The 10:1 ratio is used only while searching the validation threshold.</p>
        </Disclosure>
        <Disclosure title="Limits">
          <p>The public file has 492 frauds before deduplication and 52 in the chronological test slice, so precision and recall are noisy. Anonymized components cannot be translated into merchant or cardholder stories. The score is not treated as a calibrated probability. Simulation prevalence is a control, not the dataset base rate. This service is not a PCI-DSS certification and it does not authorize payments. Estimated avoided loss is not cash recovered.</p>
        </Disclosure>
        <h2 className="pt-2 font-serif text-xl">References</h2>
        <ul className="list-disc space-y-1 pl-5">
          <li>Dal Pozzolo, A., Caelen, O., Johnson, R. A., and Bontempi, G. Calibrating Probability with Undersampling for Unbalanced Classification. IEEE Symposium on Computational Intelligence and Data Mining, 2015.</li>
          <li>Chen, T., and Guestrin, C. XGBoost: A Scalable Tree Boosting System. KDD, 2016.</li>
          <li>Lundberg, S. M., and Lee, S.-I. A Unified Approach to Interpreting Model Predictions. NeurIPS, 2017.</li>
          <li>Lundberg, S. M., et al. From local explanations to global understanding with explainable AI for trees. Nature Machine Intelligence, 2020.</li>
          <li>Saito, T., and Rehmsmeier, M. The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets. PLOS ONE, 2015.</li>
          <li>Davis, J., and Goadrich, M. The Relationship Between Precision-Recall and ROC Curves. ICML, 2006.</li>
          <li>Elkan, C. The Foundations of Cost-Sensitive Learning. IJCAI, 2001.</li>
          <li>Gama, J., Žliobaitė, I., Bifet, A., Pechenizkiy, M., and Bouchachia, A. A survey on concept drift adaptation. ACM Computing Surveys, 2014.</li>
          <li>Webb, G. I., Hyde, R., Cao, H., Nguyen, H. L., and Petitjean, F. Characterizing concept drift. Data Mining and Knowledge Discovery, 2016.</li>
        </ul>
      </section>
    </div>
  );
}
