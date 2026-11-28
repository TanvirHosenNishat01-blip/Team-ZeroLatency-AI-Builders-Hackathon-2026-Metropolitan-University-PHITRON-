# FraudPulse AI

### Explainable, Latency-Aware Real-Time Fraud Detection Engine

![Status](https://img.shields.io/badge/Status-Proposal%20%26%20Development-orange)
![Python](https://img.shields.io/badge/Python-ML%20Engineering-3776AB?logo=python&logoColor=white)
![XGBoost](https://img.shields.io/badge/Model-XGBoost-EB6026)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Explainability](https://img.shields.io/badge/XAI-TreeSHAP-7057B8)

**AI Builders Hackathon 2026 | Track 04: FinTech & Financial Intelligence | Team LatencyZero**

*Fast, explainable, and drift-resilient fraud intelligence for digital payment systems.*

## Overview

FraudPulse AI is a proposed real-time fraud scoring and analyst triage platform for banks, payment gateways, and Mobile Financial Services (MFS) providers. It is designed to balance fraud detection effectiveness, authorization latency, feature-level explainability, and resilience to evolving fraud patterns.

Rather than relying on overall classification accuracy alone, FraudPulse AI combines cost-sensitive machine learning, asynchronous explainability, prioritized investigations, and continuous statistical drift monitoring to support financial risk decisions under severe class imbalance.

> **Project status:** This README describes the proposed architecture and development targets from the hackathon proposal and presentation. Implementation completion, measured performance, and production readiness have not been verified.

## Problem Statement

| Challenge | Operational consequence |
| --- | --- |
| Severe class imbalance and asymmetric error costs | High overall accuracy can hide missed fraud; false negatives may cause substantial financial losses. |
| Concept drift and delayed fraud labels | Evolving fraud behavior and late chargeback feedback can undermine static models. |
| Strict authorization latency budgets | Expensive inference or inline explanations can slow payment authorization. |
| Investigator alert fatigue and black-box predictions | Unprioritized alerts without clear reason codes increase manual investigation workload. |

## Core Features

| Component | Proposed functionality |
| --- | --- |
| Cost-sensitive scoring engine | XGBoost-based fraud scoring with imbalance-aware training, PR-AUC evaluation, and configurable asymmetric decision costs. |
| Decoupled authorization pipeline | Low-latency inline risk scoring separated from asynchronous explanation generation. |
| TreeSHAP explainability | Feature-level risk contributions and human-readable reason codes for selected high-risk transactions. |
| Analyst triage dashboard | Prioritized investigation queue with a target capacity of 100 high-priority alerts per day. |
| Two-tier drift sentinel | KS tests and PSI for unlabeled feature shifts, alongside delayed-label evaluation for changes in fraud behavior. |
| Risk governance | Proposed statistical monitoring dashboards and auditable decision logs. |

## System Architecture

```mermaid
flowchart TD
    A[Incoming payment transaction stream] --> B[Cost-sensitive XGBoost scoring engine]
    B --> C[Inline authorization decision support]
    B --> D[Flagged high-risk transactions]
    D --> E[Asynchronous TreeSHAP explanations]
    E --> F[Prioritized analyst triage queue]
    A --> G[KS and PSI feature drift monitoring]
    H[Delayed chargeback and fraud labels] --> I[Conditional drift and performance assessment]
    F --> I
    G --> J[Drift sentinel and retraining review]
    I --> J
    J --> K[Validated model retraining]
    K --> B
```

### Operational Workflow

1. **Ingest:** Receive transaction features from the payment stream.
2. **Score and authorize:** Estimate fraud risk using XGBoost and return a risk-based decision signal within the target latency budget.
3. **Explain:** Generate TreeSHAP attributions asynchronously for selected high-risk alerts, without blocking the authorization path.
4. **Investigate:** Present prioritized cases and positive and negative feature contributions to fraud analysts.
5. **Monitor and adapt:** Track feature-distribution shifts and evaluate delayed fraud labels to inform retraining decisions.

## AI & Machine Learning Methodology

### Cost-Sensitive Fraud Detection

The proposed classifier uses gradient-boosted decision trees (XGBoost) for structured transaction data. The baseline false-negative to false-positive cost ratio is **10:1**, configurable according to institutional risk requirements.

A baseline decision-cost metric is:

```text
Total decision cost = 10 × FN + 1 × FP
```

Here, `FN` represents missed fraudulent transactions and `FP` represents legitimate transactions incorrectly flagged as fraudulent. The weights are a proposed starting point, not verified monetary loss estimates.

PR-AUC (area under the precision-recall curve) is the primary detection-quality metric because fraudulent transactions are rare relative to legitimate transactions.

### Latency-Aware Inference

The proposed FastAPI scoring service separates transaction scoring from explanation generation. Inference will be profiled across micro-batch sizes of **1, 10, 50, and 100** transactions.

The target is below 50 milliseconds for inline prediction. Actual latency must be measured under documented hardware, workload, and batching conditions before any SLA can be claimed.

### Explainable AI (XAI)

TreeSHAP is intended to identify the model features that increase or decrease a transaction's predicted fraud risk.

The project proposes comparing two attribution approaches:

- `tree_path_dependent`: uses tree-path statistics without requiring a separate background dataset.
- `interventional`: uses a background dataset and a different feature-dependence assumption.

The comparison will assess explanation latency and attribution behavior. Feature attributions explain model predictions; they do not establish causal relationships or prove fraud.

### Two-Tier Drift Monitoring

| Monitoring tier | Method | Purpose |
| --- | --- | --- |
| Tier 1: Unlabeled covariate shift | Two-sample Kolmogorov–Smirnov (KS) tests and Population Stability Index (PSI) | Detect changes in the feature distribution, P(X). |
| Tier 2: Delayed-label assessment | Evaluate outcomes as chargeback and other fraud labels mature | Investigate changes in the conditional relationship, P(Y\|X), and model performance. |

Feature drift alone does not establish concept drift. The proposed feedback loop uses matured labels to assess whether changes warrant retraining rather than automatically replacing a model after every statistical alert.

## Operational Benchmarks

| Metric | Proposed target or evaluation plan |
| --- | --- |
| Inline prediction latency | < 50 ms |
| Micro-batch sizes | 1, 10, 50, 100 |
| Primary detection metric | PR-AUC |
| False-negative : false-positive cost ratio | 10:1 baseline; configurable |
| Daily analyst queue | Up to 100 high-priority alerts |
| Explainability | Compare TreeSHAP attribution modes |
| Drift monitoring | KS, PSI, and delayed-label assessment |

These are design targets and planned evaluation methods, not experimentally achieved results. Public dataset benchmarks and a FastAPI streaming pilot are planned milestones.

## Proposed Technology Stack

| Layer | Technology |
| --- | --- |
| Programming language | Python |
| Machine learning | XGBoost |
| Explainable AI | SHAP / TreeSHAP |
| Backend and inference API | FastAPI |
| Stream processing | Stream workers and micro-batching |
| Statistical monitoring | KS test and PSI |
| Frontend | Analyst triage dashboard (framework not yet specified) |
| Deployment | B2B SaaS, on-premise or private VPC options |

## Target Users & Expected Impact

- **Banks, payment gateways, and MFS providers:** Reduce fraud losses, chargeback exposure, and unnecessary transaction declines.
- **Fraud analysts and investigation teams:** Prioritize high-risk cases with concise model explanations and a manageable review queue.
- **ML operations and risk governance teams:** Monitor distribution shifts, assess delayed-label performance, and maintain traceable risk decisions.
- **Legitimate customers:** Benefit from reduced unnecessary payment friction.

These benefits are expected outcomes that require validation through experiments and pilot deployments.

## Responsible AI & Financial Risk Governance

Recommended implementation safeguards include:

- Protecting sensitive transaction data and keeping credentials and confidential datasets out of the public repository.
- Maintaining human oversight for escalated or disputed decisions.
- Evaluating false declines and potential disparities across relevant customer groups where lawful and appropriate.
- Recording model versions, decision thresholds, risk scores, and reason codes with appropriate access controls.
- Validating models before retraining or production deployment, including safeguards against data leakage and delayed-label bias.

FraudPulse AI is intended as decision-support technology. A high risk score is not proof of fraudulent activity, and the system does not currently claim regulatory certification or production compliance.

## Business Model

FraudPulse AI proposes a B2B SaaS and enterprise licensing model:

- **Tiered API pricing:** Monthly platform fee plus volume-based pricing per 10,000 scored transactions.
- **Enterprise deployment:** Annual licensing with on-premise or VPC deployment, dedicated drift-monitoring connectors, and institution-specific cost calibration.
- **Value measurement:** Prevented fraud losses, reduced manual investigation hours, and operational efficiency.

## Development Roadmap

The following milestones reflect planned work rather than confirmed implementation status.

- [ ] Select public transaction datasets and establish baseline benchmarks.
- [ ] Develop imbalance-aware XGBoost training and cost-sensitive threshold evaluation.
- [ ] Build and profile the FastAPI scoring and micro-batch pipeline.
- [ ] Implement asynchronous TreeSHAP explanations and reason codes.
- [ ] Develop the prioritized analyst triage dashboard.
- [ ] Implement KS/PSI monitoring and delayed-label feedback.
- [ ] Validate latency, detection quality, operational cost, and drift behavior.
- [ ] Conduct a streaming pilot and document reproducible results.

## Getting Started

Repository-specific setup instructions, dependency versions, dataset references, API endpoints, and execution commands will be documented once the implementation and repository structure are finalized. No unverified installation or run commands are provided here.

## Team LatencyZero

| Team Member | University | Role | Planned Contribution |
| --- | --- | --- | --- |
| **Tanvir Hosen Nishat** | American International University-Bangladesh (AIUB) | Team Lead & ML Architect | Cost-sensitive scoring, TreeSHAP pipeline, drift design |
| Mahfuz Ahmed | American International University-Bangladesh (AIUB) | Backend & Streaming Engineer | FastAPI inference and micro-batch workers |
| Ishtiaque Mahmud Sakif | American International University-Bangladesh (AIUB) | Data & Drift Engineer | Feature pipelines, KS/PSI monitoring, delayed-label loop |
| Hosni Rabbani | BRAC University | Frontend & Analyst UX Lead | Investigator triage dashboard and TreeSHAP reason codes |

## Hackathon Submission

| Item | Details |
| --- | --- |
| Event | AI Builders Hackathon 2026 |
| Track | 04 — FinTech & Financial Intelligence |
| Team | LatencyZero |
| Project | FraudPulse AI |

Project documentation: *Project Idea Proposal – FraudPulse AI (Team-LatencyZero)* and *FraudPulse AI (Presentation Slide)*.

## License

A project license has not yet been specified. Please refer to the repository's license information once it is published.

---

**FraudPulse AI — Fast, Explainable, and Drift-Resilient Fraud Intelligence.**

Developed by **Team LatencyZero** for the AI Builders Hackathon 2026.
