export function roleLabel(role: string) {
  if (role === "payment_ops") return "Payment operations";
  if (role === "fraud_analyst") return "Fraud analyst";
  if (role === "ml_engineer") return "ML engineer";
  return role.replaceAll("_", " ");
}

export function recommendationCopy(value: string) {
  if (value === "APPROVE") return "Approve";
  if (value === "REVIEW") return "Review";
  if (value === "DECLINE") return "Decline";
  return value;
}

export function riskCopy(value: string) {
  if (value === "low") return "Low risk";
  if (value === "medium") return "Moderate risk";
  if (value === "high") return "High risk";
  if (value === "critical") return "Critical risk";
  return value;
}

export function recommendationDetail(value: string) {
  if (value === "APPROVE") return "The score is below the review band. This is not a payment authorization.";
  if (value === "REVIEW") return "A person should look at this payment. The score is not proof of fraud.";
  if (value === "DECLINE") return "Stop this payment and open an investigation. The score is not proof of fraud.";
  return value;
}

export function driftHeadline(status: string) {
  if (status === "significant") return "Transaction patterns have changed significantly.";
  if (status === "moderate") return "Transaction patterns have shifted somewhat.";
  if (status === "stable") return "Transaction patterns look stable.";
  return "There are not enough recent transactions to judge a pattern change.";
}

export function driftAction(recommendation: string) {
  if (recommendation === "hold") return "Keep the current model. No replacement is suggested.";
  if (recommendation === "watch") return "Keep watching. Do not replace the model from this signal.";
  if (recommendation === "retrain_review") return "An engineer can review a new candidate. The current model stays until someone approves a change.";
  return recommendation ? `Suggested action: ${recommendation}.` : "Open the details before changing the model.";
}

export function explanationStatus(status: string | null) {
  if (!status || status === "not_queued") return "No explanation was requested. Explanations are prepared only for cases in the investigation queue.";
  if (status === "queued" || status === "running") return "Preparing an explanation for this risk assessment.";
  if (status === "ready") return "An explanation is ready. Feature attributions are not causes and do not prove fraud.";
  if (status === "failed") return "The explanation could not be prepared. The case is still in the queue.";
  return status;
}

export function modelLifecycle(status: string) {
  if (status === "champion") return "Active model";
  if (status === "candidate") return "Candidate model";
  if (status === "archived") return "Archived";
  return status;
}

export function scenarioCopy(scenario: string) {
  if (scenario === "baseline") return "Replay a mixed sample from the held-out period. Features are unchanged.";
  if (scenario === "covariate_shift") return "Shift V1–V4 by +2 so the input pattern changes. Labels stay with the original rows.";
  if (scenario === "conditional_drift") return "Change some released labels when V14 is very low. Features stay the same.";
  if (scenario === "benchmark_replay") return "Replay the earliest pool rows in order, ignoring the prevalence control.";
  return scenario;
}
