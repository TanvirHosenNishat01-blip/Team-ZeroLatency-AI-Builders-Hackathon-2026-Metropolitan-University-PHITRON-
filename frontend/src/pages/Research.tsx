import { useQuery } from "@tanstack/react-query";
import { api, num } from "../lib/api";
import { Card, State } from "../components/ui";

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
    <div className="max-w-3xl">
      <h1 className="font-serif text-3xl">Research and methodology</h1>
      <p className="mt-2 text-sm text-slate-700">FraudPulse scores a severe class imbalance under a 10:1 false-negative to false-positive decision cost, keeps TreeSHAP off the authorization path, and separates unlabeled shift from mature-label evidence. The numbers below are the benchmark run, not a target.</p>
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
        <h2 className="font-serif text-2xl">What the pipeline does</h2>
        <p>Class weights during training are not the 10:1 operating cost. The selected model uses scale_pos_weight 1. A second model used the training negative-to-positive ratio, about 542, and lost on validation PR-AUC. The 10:1 ratio is applied only when the validation threshold is searched. Changing the ratio requires a new validation search, not a silent edit of the booster.</p>
        <p>The authorization request builds features, scores the booster, and writes the decision. It does not call TreeSHAP. High and critical scores are admitted until the daily counter reaches 100. Overflow is stored separately. A live stream cannot know which 100 alerts would have been the day's highest, so the queue does not evict an active case to make room.</p>
        <p>Explanations use exact TreeSHAP in margin space, once with tree_path_dependent and once with interventional on a fixed background. Positive and negative reason codes are emitted only when the feature is present and the contribution has that sign. V1–V28 stay labeled as anonymized PCA components.</p>
        <p>Tier 1 reports PSI and two-sample KS, with Benjamini-Hochberg adjustment on the feature p-values and a minimum KS statistic so a huge sample cannot flag a trivial difference by itself. Tier 2 ignores labels whose mature time is still in the future. Those pending labels are not counted as legitimate. A PSI alarm is not concept drift. A drop in mature-cohort cost is not, by itself, proof that P(Y|X) changed. The champion changes only after a person promotes a candidate.</p>
        <h2 className="font-serif text-2xl">Business narrative</h2>
        <p>The proposal describes a B2B offer: a platform fee plus a price per 10,000 scored transactions, and an annual on-premises or VPC license with a custom cost matrix. This demo does not bill anyone and does not move money. The cost figures on the overview are decision counts and, where mature labels exist, amount sums. Estimated avoided loss is not cash recovered.</p>
        <h2 className="font-serif text-2xl">Limits</h2>
        <p>The public file has 492 frauds before deduplication and 52 in the chronological test slice, so precision and recall are noisy. V1–V28 cannot be translated into merchant or cardholder stories. The model is not calibrated to a theoretical Bayes threshold after any class weighting, which is why the threshold is searched. Simulation prevalence is a control, not the dataset base rate. This service is not a PCI-DSS certification and it does not authorize payments.</p>
        <h2 className="font-serif text-2xl">References</h2>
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
