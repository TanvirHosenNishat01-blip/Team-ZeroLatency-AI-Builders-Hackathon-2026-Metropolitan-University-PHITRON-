# Research limitations

The proposal asks for a cost-sensitive scorer, a sub-50 ms batch path, TreeSHAP off that path, a daily investigation cap, and a two-tier drift check that does not pretend PSI is concept drift. This repository does those jobs on the public ULB file. The limits below are part of the result.

The test slice has 52 frauds. Precision 0.696 and recall 0.750 will move if the slice moves. PR-AUC fell from 0.870 on validation to 0.760 on test. That gap is reported, not fitted away.

Random forest at threshold 0.5 had a test decision cost of 138 against the selected model's 147, and a test PR-AUC 0.0003 higher. Validation PR-AUC still favored the unweighted XGBoost model (0.870 versus 0.862), which is why the forest was not deployed. A reader who selects on test cost would choose differently. This project does not.

The cost-sensitive XGBoost, with `scale_pos_weight` about 542, lost on validation PR-AUC (0.847 versus 0.870). Reweighting the loss did not improve the metric the proposal treats as primary. The 10:1 ratio is applied at the threshold, not inside the booster. The theoretical Bayes cut was not the operating point.

`V1`–`V28` are principal components. Reason codes cannot be narrated as merchant category or cardholder habit. TreeSHAP agreement between path-dependent and interventional methods was high on 40 rows (mean cosine 0.957) and is still an attribution in log-odds, not a cause.

The 50 ms p95 target holds for inference at batches 1, 10, 50, and 100 (all p95 under 0.52 ms) and for full HTTP at batches 1, 10, and 50. It does not hold for full HTTP at batch 100 (p95 82.2 ms, n=25) or for the in-process service-plus-commit path at batches 50 and 100 (p95 58.2 ms and 68.0 ms, n=5). The database commit is the part that grows.

The live drift reading is dominated by a simulation that adds 2 to V1–V4 and by hour features whose bins are empty relative to the training reference. Tier 2 did not flag degradation. The sentinel does not confirm concept drift, and it does not swap the model. The mature-cohort PR-AUC of 0.964 is on an elevated simulated prevalence and is not a replacement for the test PR-AUC.

Simulation labels are the dataset's own labels, attached after scoring, or a deterministic flip under `conditional_drift`. They are not chargebacks. Pending labels are not legitimate, and a delay of 0 in the demo skips the wait a real chargeback would have.

LightGBM was not trained. MLflow was not used. Docker Compose was not run on this machine. The rate limit is per process. The JWT secret and the three passwords are demo values. Nothing here is a PCI-DSS attestation or a payment authorization.

References, as cited on the research page: Dal Pozzolo et al., IEEE CIDM 2015; Chen and Guestrin, KDD 2016; Lundberg and Lee, NeurIPS 2017; Lundberg et al., Nature Machine Intelligence 2020; Saito and Rehmsmeier, PLOS ONE 2015; Davis and Goadrich, ICML 2006; Elkan, IJCAI 2001; Gama et al., ACM Computing Surveys 2014; Webb et al., Data Mining and Knowledge Discovery 2016.
