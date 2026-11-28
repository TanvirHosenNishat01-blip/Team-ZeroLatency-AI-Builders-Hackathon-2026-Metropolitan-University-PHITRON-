# FraudPulse documents

These files are written from the run on 28 November 2026 (Asia/Dhaka). Figures that were not measured are omitted.

| Document | What it records |
| --- | --- |
| [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) | Request path, queue, and what stays off the score |
| [DATASET_DOCUMENTATION.md](DATASET_DOCUMENTATION.md) | File, hash, dedup, chronological split |
| [MODEL_TRAINING_REPORT.md](MODEL_TRAINING_REPORT.md) | Fits, early stopping, why this booster |
| [MODEL_CARD.md](MODEL_CARD.md) | Champion card |
| [EXPERIMENTAL_RESULTS.md](EXPERIMENTAL_RESULTS.md) | Comparison table, validation versus test |
| [LATENCY_BENCHMARK_REPORT.md](LATENCY_BENCHMARK_REPORT.md) | Earlier stage timings. The later HTTP run is in the engineering audit |
| [FINAL_ENGINEERING_AUDIT.md](FINAL_ENGINEERING_AUDIT.md) | Batch insert, n=200 latency, cap, drift, and retrain checks |
| [REQUIREMENT_TRACEABILITY.md](REQUIREMENT_TRACEABILITY.md) | Requirement to the check that covers it |
| [FINAL_UI_UX_REFINEMENT_REPORT.md](FINAL_UI_UX_REFINEMENT_REPORT.md) | First readability pass |
| [FINAL_PREMIUM_UI_UX_REPORT.md](FINAL_PREMIUM_UI_UX_REPORT.md) | Simple and Advanced views, type, and the overflow sweep |
| [EXPLAINABLE_AI_REPORT.md](EXPLAINABLE_AI_REPORT.md) | TreeSHAP, both methods, reason-code rules |
| [DRIFT_MONITORING_REPORT.md](DRIFT_MONITORING_REPORT.md) | The live sentinel reading after the shift simulation |
| [DATA_LEAKAGE_AUDIT.md](DATA_LEAKAGE_AUDIT.md) | What was kept out of training and scoring |
| [API_DOCUMENTATION.md](API_DOCUMENTATION.md) | HTTP surface |
| [SECURITY_REPORT.md](SECURITY_REPORT.md) | Controls and the demo limits |
| [TEST_REPORT.md](TEST_REPORT.md) | Commands and results |
| [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) | Native commands that ran, and compose that did not |
| [DEMO_GUIDE.md](DEMO_GUIDE.md) | What is in the database and how to walk the UI |
| [RESEARCH_LIMITATIONS.md](RESEARCH_LIMITATIONS.md) | What this study does not show |
| [../IMPLEMENTATION_PROGRESS.md](../IMPLEMENTATION_PROGRESS.md) | Phase log |

The engineering report copied for the project store is separate from this folder. It summarizes the same measurements.
