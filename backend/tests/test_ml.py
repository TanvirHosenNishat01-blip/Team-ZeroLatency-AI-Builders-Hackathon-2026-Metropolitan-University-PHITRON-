"""Model contract tests. They use the saved benchmark artifacts, not invented scores."""

import json
from pathlib import Path

import numpy as np

from fraudpulse.cost import decision_cost, select_threshold
from fraudpulse.drift import population_stability_index, tier2_report
from fraudpulse.explain import explain_row
from fraudpulse.model import load_scoring_model
from fraudpulse.paths import ARTIFACTS, DATASET_CSV, EXPERIMENT_LOG, MODEL_META_JSON, SHAP_BACKGROUND_NPZ
from fraudpulse.preprocess import transform, vector_from_parts


def test_cost_math():
    stats = decision_cost(np.array([1, 1, 0, 0]), np.array([1, 0, 1, 0]), fn_cost=10, fp_cost=1)
    assert stats["fn"] == 1
    assert stats["fp"] == 1
    assert stats["tp"] == 1
    assert stats["tn"] == 1
    assert stats["total_cost"] == 11


def test_threshold_comes_from_validation_scores_only():
    meta = json.loads(MODEL_META_JSON.read_text())
    loaded = np.load(ARTIFACTS / "validation_scores.npz")
    chosen = select_threshold(loaded["y"], loaded["proba"], meta["fn_cost"], meta["fp_cost"])
    assert chosen["threshold"] == meta["threshold"]
    assert chosen["cost"]["total_cost"] < chosen["conventional_0_5"]["total_cost"]


def test_no_smote_and_no_label_in_features():
    meta = json.loads(EXPERIMENT_LOG.read_text())
    assert meta["no_smote"] is True
    assert meta["resampling"] == "none"
    names = meta["dataset"]["split"]["bounds"]
    assert names["train"]["rows"] == meta["dataset"]["deduplication"]["rows_after"] - names["val"]["rows"] - names["test"]["rows"]
    model = load_scoring_model()
    assert "Class" not in model.feature_names
    assert model.feature_names[0] == "log_amount"
    text = (Path(__file__).resolve().parents[2] / "backend" / "app" / "services" / "scoring.py").read_text()
    assert "sim_pool_labels" not in text
    assert "explain_row" not in text
    assert "import shap" not in text


def test_scaler_and_reproducible_fixture():
    model = load_scoring_model()
    # Train-fitted scaler: a constant log-amount equal to the training mean scales to 0.
    raw = np.zeros((1, 31))
    raw[0, 0] = model.preprocessor["log_amount_mean"]
    scaled = transform(raw, model.preprocessor)
    assert abs(float(scaled[0, 0])) < 1e-6
    if not DATASET_CSV.exists():
        return
    from fraudpulse.data_pipeline import prepare_dataset
    from fraudpulse.preprocess import frame_to_matrix

    parts = prepare_dataset(DATASET_CSV)["parts"]
    raw = frame_to_matrix(parts["test"])
    scores = model.predict_proba(raw[:5])[:, 1]
    fixture = model.meta["score_fixture_first_five_test_rows"]
    for index, row in enumerate(fixture):
        assert abs(float(scores[index]) - row["score"]) < 1e-6


def test_tree_shap_reconstruction_and_labels():
    model = load_scoring_model()
    background = np.load(SHAP_BACKGROUND_NPZ)["x"]
    explained = explain_row(model.booster, background[0], background[:120])
    assert explained["output_space"] == "margin_log_odds"
    assert explained["tree_path_dependent"]["reconstruction_abs_error"] < 1e-4
    assert explained["interventional"]["reconstruction_abs_error"] < 1e-4
    assert explained["comparison"]["same_output_space"] is True
    labels = [item["label"] for item in explained["tree_path_dependent"]["reason_codes"]["positive"]]
    assert labels
    assert all("PCA" in label or "amount" in label or "Hour" in label for label in labels)
    assert "cardholder" not in " ".join(labels).lower()


def test_psi_shift_and_pending_labels_are_not_legitimate():
    rng = np.random.default_rng(0)
    reference = rng.normal(size=2000)
    stable = population_stability_index(reference, rng.normal(size=2000))
    shifted = population_stability_index(reference, rng.normal(loc=2.0, size=2000))
    assert stable["psi"] is not None and stable["psi"] < 0.1
    assert shifted["psi"] > 0.25
    # Pending rows are not passed in. A one-class mature set must not be called legitimate.
    report = tier2_report(
        y_true=np.array([]),
        proba=np.array([]),
        threshold=0.1,
        fn_cost=10,
        fp_cost=1,
        reference_pr_auc=0.76,
        reference_cost=147,
        pending_count=12,
    )
    assert report["pending_labels_excluded"] is True
    assert report["pending_count"] == 12
    assert report["mature_count"] == 0
    assert report["degradation"] is False
