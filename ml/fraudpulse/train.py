"""Train baselines and the cost-sensitive XGBoost scorer.

The operating threshold is chosen on validation cost only. Test labels are
used once, after that choice, to report metrics. No SMOTE.
"""

from __future__ import annotations

import json
import platform
import time
from datetime import datetime, timezone

import numpy as np
import xgboost as xgb
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.calibration import calibration_curve

from fraudpulse.constants import (
    DEFAULT_FN_COST,
    DEFAULT_FP_COST,
    FEATURE_NAMES,
    SEED,
)
from fraudpulse.cost import decision_cost, downsample_sweep, predict_at_threshold, select_threshold
from fraudpulse.data_pipeline import prepare_dataset, write_quality_report
from fraudpulse.explain import explain_row, global_mean_abs
from fraudpulse.figures import (
    save_calibration,
    save_confusion,
    save_cost_bars,
    save_importance,
    save_model_comparison,
    save_pr_roc,
    save_threshold_cost,
)
from fraudpulse.metrics import compute_metrics, curve_payloads
from fraudpulse.paths import (
    ARTIFACTS,
    CURRENT_JSON,
    DATASET_CSV,
    EXPERIMENT_LOG,
    EXPERIMENTS,
    FIGURES,
    MODEL_META_JSON,
    MODEL_UBJ,
    PREPROCESSOR_JSON,
    REFERENCE_NPZ,
    ROOT,
    SHAP_BACKGROUND_NPZ,
    SIM_FEATURES_NPZ,
    SIM_LABELS_NPY,
)
from fraudpulse.preprocess import fit_preprocessor, frame_to_matrix, save_preprocessor, transform


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _booster_proba(booster: xgb.Booster, matrix: np.ndarray) -> np.ndarray:
    dmatrix = xgb.DMatrix(matrix, feature_names=list(FEATURE_NAMES))
    return np.asarray(booster.predict(dmatrix), dtype=float).reshape(-1)


def _fit_xgb(
    x_train,
    y_train,
    x_val,
    y_val,
    scale_pos_weight: float,
    n_estimators: int = 400,
    early_stopping_rounds: int = 40,
) -> tuple[xgb.Booster, dict]:
    clf = xgb.XGBClassifier(
        n_estimators=n_estimators,
        max_depth=5,
        learning_rate=0.08,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=5,
        reg_lambda=1.0,
        gamma=0.0,
        objective="binary:logistic",
        eval_metric="aucpr",
        tree_method="hist",
        random_state=SEED,
        n_jobs=4,
        early_stopping_rounds=early_stopping_rounds,
        scale_pos_weight=scale_pos_weight,
    )
    started = time.perf_counter()
    clf.fit(x_train, y_train, eval_set=[(x_val, y_val)], verbose=False)
    elapsed = time.perf_counter() - started
    best = int(clf.best_iteration)
    booster = clf.get_booster()[: best + 1]
    booster.feature_names = list(FEATURE_NAMES)
    return booster, {
        "best_iteration": best,
        "trees_kept": best + 1,
        "trees_fit_before_trim": int(clf.get_booster().num_boosted_rounds()),
        "scale_pos_weight": float(scale_pos_weight),
        "fit_seconds": elapsed,
        "params": {
            "n_estimators_cap": n_estimators,
            "max_depth": 5,
            "learning_rate": 0.08,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "min_child_weight": 5,
            "reg_lambda": 1.0,
            "eval_metric": "aucpr",
            "early_stopping_rounds": early_stopping_rounds,
            "tree_method": "hist",
            "seed": SEED,
        },
    }


def _background_index(y_train: np.ndarray) -> np.ndarray:
    fraud = np.flatnonzero(y_train == 1)[:40]
    legit = np.flatnonzero(y_train == 0)
    step = max(1, len(legit) // 260)
    legit = legit[::step][:260]
    return np.sort(np.concatenate([fraud, legit]))


def _reference_index(n: int, size: int = 8000) -> np.ndarray:
    if n <= size:
        return np.arange(n)
    return np.linspace(0, n - 1, size).astype(int)


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, float) and (np.isnan(value) or np.isinf(value)):
        return None
    return value


def train(fn_cost: float = DEFAULT_FN_COST, fp_cost: float = DEFAULT_FP_COST) -> dict:
    np.random.seed(SEED)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    EXPERIMENTS.mkdir(parents=True, exist_ok=True)
    prepared = prepare_dataset(DATASET_CSV)
    quality_path = ROOT / "reports" / "data_quality.json"
    write_quality_report(prepared["report"], quality_path)
    parts = prepared["parts"]
    raw = {name: frame_to_matrix(frame) for name, frame in parts.items()}
    y = {name: frame["Class"].to_numpy(dtype=int) for name, frame in parts.items()}
    preprocessor = fit_preprocessor(raw["train"])
    save_preprocessor(preprocessor, PREPROCESSOR_JSON)
    x = {name: transform(raw[name], preprocessor) for name in raw}
    # Train-only check: scaled log-amount mean is ~0.
    train_mean = float(np.mean(x["train"][:, 0]))
    if abs(train_mean) > 1e-6:
        raise RuntimeError(f"train scaled log-amount mean is {train_mean}")

    negatives = int(np.sum(y["train"] == 0))
    positives = int(np.sum(y["train"] == 1))
    imbalance_weight = float(negatives / max(positives, 1))
    wall = {}
    comparison = []

    def add_row(name, family, proba_val, proba_test, threshold, fit_seconds, extra=None, selected=False):
        val_metrics = compute_metrics(y["val"], proba_val, threshold, fn_cost, fp_cost)
        test_metrics = compute_metrics(y["test"], proba_test, threshold, fn_cost, fp_cost)
        row = {
            "name": name,
            "family": family,
            "threshold": float(threshold),
            "threshold_source": "fixed_0.5" if abs(threshold - 0.5) < 1e-12 else "validation_cost",
            "fit_seconds": fit_seconds,
            "validation": val_metrics,
            "test": test_metrics,
            "selected": selected,
        }
        if extra:
            row["extra"] = extra
        comparison.append(row)
        return row

    started = time.perf_counter()
    dummy = DummyClassifier(strategy="prior", random_state=SEED)
    dummy.fit(x["train"], y["train"])
    wall["dummy"] = time.perf_counter() - started
    add_row("dummy_prior", "baseline", dummy.predict_proba(x["val"])[:, 1], dummy.predict_proba(x["test"])[:, 1], 0.5, wall["dummy"])

    started = time.perf_counter()
    logit = LogisticRegression(C=1.0, class_weight="balanced", solver="lbfgs", max_iter=500, random_state=SEED)
    logit.fit(x["train"], y["train"])
    wall["logistic"] = time.perf_counter() - started
    add_row("logistic_balanced", "baseline", logit.predict_proba(x["val"])[:, 1], logit.predict_proba(x["test"])[:, 1], 0.5, wall["logistic"])

    started = time.perf_counter()
    forest = RandomForestClassifier(
        n_estimators=80,
        max_depth=10,
        min_samples_leaf=20,
        max_features="sqrt",
        class_weight="balanced_subsample",
        n_jobs=4,
        random_state=SEED,
    )
    forest.fit(x["train"], y["train"])
    wall["random_forest"] = time.perf_counter() - started
    add_row("random_forest_balanced", "baseline", forest.predict_proba(x["val"])[:, 1], forest.predict_proba(x["test"])[:, 1], 0.5, wall["random_forest"])

    booster_std, info_std = _fit_xgb(x["train"], y["train"], x["val"], y["val"], scale_pos_weight=1.0)
    proba_std = {name: _booster_proba(booster_std, x[name]) for name in ("val", "test")}
    wall["xgboost_standard"] = info_std["fit_seconds"]
    add_row("xgboost_standard_t0.5", "xgboost", proba_std["val"], proba_std["test"], 0.5, info_std["fit_seconds"], extra=info_std)
    tuned_std = select_threshold(y["val"], proba_std["val"], fn_cost, fp_cost)
    add_row(
        "xgboost_standard_cost_threshold",
        "xgboost",
        proba_std["val"],
        proba_std["test"],
        tuned_std["threshold"],
        info_std["fit_seconds"],
        extra={"threshold_search_validation_cost": tuned_std["cost"], "conventional_validation": tuned_std["conventional_0_5"]},
    )

    booster_cs, info_cs = _fit_xgb(x["train"], y["train"], x["val"], y["val"], scale_pos_weight=imbalance_weight)
    proba_cs = {name: _booster_proba(booster_cs, x[name]) for name in ("val", "test")}
    wall["xgboost_cost_sensitive"] = info_cs["fit_seconds"]
    add_row(
        "xgboost_cost_sensitive_t0.5",
        "xgboost",
        proba_cs["val"],
        proba_cs["test"],
        0.5,
        info_cs["fit_seconds"],
        extra={**info_cs, "training_weight_note": "scale_pos_weight = n_neg/n_pos on the training split. The 10:1 ratio is not inside this weight."},
    )
    tuned_cs = select_threshold(y["val"], proba_cs["val"], fn_cost, fp_cost)
    add_row(
        "xgboost_cost_sensitive_cost_threshold",
        "xgboost",
        proba_cs["val"],
        proba_cs["test"],
        tuned_cs["threshold"],
        info_cs["fit_seconds"],
        extra={"threshold_search_validation_cost": tuned_cs["cost"], "conventional_validation": tuned_cs["conventional_0_5"]},
    )

    # Primary metric: validation PR-AUC. Deployment is an XGBoost model so TreeSHAP stays defined.
    xgb_choices = {
        "xgboost_standard": (booster_std, info_std, proba_std, tuned_std),
        "xgboost_cost_sensitive": (booster_cs, info_cs, proba_cs, tuned_cs),
    }
    def val_ap(key):
        return next(row["validation"]["pr_auc"] for row in comparison if row["name"] == f"{key}_t0.5")

    ranking = sorted(xgb_choices, key=lambda key: (val_ap(key),), reverse=True)
    selected_key = ranking[0]
    if abs(val_ap("xgboost_cost_sensitive") - val_ap("xgboost_standard")) < 1e-4:
        selected_key = "xgboost_cost_sensitive"
    booster, info, proba, tuned = xgb_choices[selected_key]
    selected_name = f"{selected_key}_cost_threshold"
    for row in comparison:
        row["selected"] = row["name"] == selected_name
        if row["selected"]:
            row["role"] = "threshold_tuned_selected"
            row.setdefault("extra", {})
            row["extra"]["base_model"] = selected_key
            row["extra"]["validation_pr_auc_ranking"] = {key: val_ap(key) for key in ranking}
    selected_row = next(row for row in comparison if row["selected"])

    model_version = f"{selected_key}-v1"
    MODEL_UBJ.parent.mkdir(parents=True, exist_ok=True)
    booster.save_model(str(MODEL_UBJ))
    version_dir = ARTIFACTS / "models" / model_version
    version_dir.mkdir(parents=True, exist_ok=True)
    booster.save_model(str(version_dir / "model.ubj"))
    save_preprocessor(preprocessor, version_dir / "preprocessor.json")

    gain = booster.get_score(importance_type="gain")
    gain_ranked = [
        {"feature": name, "gain": float(gain.get(name, 0.0))}
        for name in FEATURE_NAMES
    ]
    gain_ranked.sort(key=lambda item: -item["gain"])

    bg_idx = _background_index(y["train"])
    background = x["train"][bg_idx]
    ref_idx = _reference_index(len(y["train"]))
    reference_x = x["train"][ref_idx]
    reference_scores = _booster_proba(booster, reference_x)
    np.savez_compressed(SHAP_BACKGROUND_NPZ, x=background, feature_names=np.array(FEATURE_NAMES))
    np.savez_compressed(
        REFERENCE_NPZ,
        x=reference_x,
        score=reference_scores,
        feature_names=np.array(FEATURE_NAMES),
    )

    # Simulation pool: every test fraud plus the earliest legitimate test rows.
    fraud_idx = np.flatnonzero(y["test"] == 1)
    legit_idx = np.flatnonzero(y["test"] == 0)[:2000]
    pool_idx = np.concatenate([fraud_idx, legit_idx])
    pool = parts["test"].iloc[pool_idx]
    np.savez_compressed(
        SIM_FEATURES_NPZ,
        time=pool["Time"].to_numpy(dtype=float),
        amount=pool["Amount"].to_numpy(dtype=float),
        v=pool[[f"V{i}" for i in range(1, 29)]].to_numpy(dtype=float),
        pool_index=pool_idx.astype(int),
    )
    np.save(SIM_LABELS_NPY, pool["Class"].to_numpy(dtype=int))

    shap_started = time.perf_counter()
    global_shap = global_mean_abs(booster, background)
    sample_rows = background[:40]
    method_rows = [explain_row(booster, sample_rows[i], background) for i in range(len(sample_rows))]
    cosines = [row["comparison"]["cosine"] for row in method_rows if row["comparison"]["cosine"] is not None]
    pearsons = [row["comparison"]["pearson"] for row in method_rows if row["comparison"]["pearson"] is not None]
    path_err = [row["tree_path_dependent"]["reconstruction_abs_error"] for row in method_rows]
    inter_err = [row["interventional"]["reconstruction_abs_error"] for row in method_rows]
    shap_summary = {
        "rows_compared": len(method_rows),
        "background_rows": int(len(background)),
        "output_space": "margin_log_odds",
        "mean_cosine": float(np.mean(cosines)) if cosines else None,
        "mean_pearson": float(np.mean(pearsons)) if pearsons else None,
        "max_path_reconstruction_abs_error": float(np.max(path_err)) if path_err else None,
        "max_interventional_reconstruction_abs_error": float(np.max(inter_err)) if inter_err else None,
        "seconds": time.perf_counter() - shap_started,
        "global_mean_abs_top": global_shap["ranked"][:15],
    }

    test_metrics = selected_row["test"]
    val_metrics = selected_row["validation"]
    curves = curve_payloads(y["test"], proba["test"])
    prob_true, prob_pred = calibration_curve(y["test"], proba["test"], n_bins=10, strategy="quantile")
    val_sweep = downsample_sweep(y["val"], proba["val"], fn_cost, fp_cost)
    test_sweep = downsample_sweep(y["test"], proba["test"], fn_cost, fp_cost)
    conventional_test = compute_metrics(y["test"], proba["test"], 0.5, fn_cost, fp_cost)
    bayes = fp_cost / (fn_cost + fp_cost)
    bayes_val = decision_cost(y["val"], predict_at_threshold(proba["val"], bayes), fn_cost, fp_cost)

    save_pr_roc(curves["pr"], curves["roc"], FIGURES / "pr_roc_test.png", "untouched test split")
    save_confusion(test_metrics["confusion_matrix"]["matrix"], FIGURES / "confusion_test.png", "Selected model, test split, validation threshold")
    save_threshold_cost(val_sweep, test_sweep, tuned["threshold"], FIGURES / "threshold_cost.png")
    save_model_comparison(
        [
            {"name": row["name"], "pr_auc": row["test"]["pr_auc"], "selected": row["selected"]}
            for row in comparison
        ],
        FIGURES / "model_comparison.png",
    )
    save_calibration([float(v) for v in prob_pred], [float(v) for v in prob_true], FIGURES / "calibration_test.png")
    save_importance(gain_ranked, FIGURES / "feature_importance_gain.png", "XGBoost gain (selected booster)", "gain")
    save_importance(global_shap["ranked"], FIGURES / "feature_importance_shap.png", "Mean |TreeSHAP| on the training background", "mean_abs_shap")
    save_cost_bars(
        [
            {"name": row["name"], "total_cost": row["test"]["financial_cost"]["total_cost"]}
            for row in comparison
        ],
        FIGURES / "cost_analysis.png",
    )

    # Known-score fixture: first five test rows, for the reproducibility test.
    fixture = []
    for i in range(5):
        fixture.append(
            {
                "test_row": i,
                "score": float(proba["test"][i]),
                "label_withheld_from_scorer": True,
            }
        )

    meta = {
        "model_version": model_version,
        "algorithm": "xgboost",
        "selected_variant": selected_key,
        "selection_rule": (
            "Among the two XGBoost variants, choose the higher validation PR-AUC "
            "(average precision). If the absolute gap is under 1e-4, choose the "
            "cost-sensitive variant. The operating threshold minimizes "
            f"{fn_cost:g}*FN + {fp_cost:g}*FP on validation scores only. "
            "Test metrics are not an input to either choice. "
            "Logistic regression and random forest are baselines and are not deployed, "
            "because the explanation path requires a tree booster."
        ),
        "selection_reason": (
            f"Selected {selected_key} with validation PR-AUC {val_ap(selected_key):.6f}. "
            f"Standard validation PR-AUC was {val_ap('xgboost_standard'):.6f}. "
            f"Validation cost at the chosen threshold {tuned['threshold']:.6f} "
            f"was {tuned['cost']['total_cost']:.1f}, versus {tuned['conventional_0_5']['total_cost']:.1f} at 0.5."
        ),
        "seed": SEED,
        "trained_at": _now(),
        "threshold": float(tuned["threshold"]),
        "threshold_source": "validation_cost_minimization",
        "fn_cost": fn_cost,
        "fp_cost": fp_cost,
        "bayes_threshold_not_used": bayes,
        "bayes_threshold_validation_cost": bayes_val,
        "training_class_weight": {
            "standard_scale_pos_weight": 1.0,
            "cost_sensitive_scale_pos_weight": imbalance_weight,
            "train_negatives": negatives,
            "train_positives": positives,
            "interaction": (
                "scale_pos_weight changes the loss, so predicted probabilities are not "
                "frequencies and the theoretical threshold fp/(fn+fp) is not the operating point. "
                "The 10:1 ratio is applied only when the validation threshold is chosen. "
                "Changing the operational ratio does not require retraining; it requires a new validation search."
            ),
        },
        "no_smote": True,
        "lightgbm": "not_trained",
        "dataset": prepared["report"],
        "fit": info,
        "validation_metrics": val_metrics,
        "test_metrics": test_metrics,
        "conventional_0_5_test_metrics": conventional_test,
        "comparison": comparison,
        "curves_test": curves,
        "calibration_test": {"prob_pred": [float(v) for v in prob_pred], "prob_true": [float(v) for v in prob_true]},
        "threshold_sweep_validation": val_sweep,
        "threshold_sweep_test_not_used_for_selection": test_sweep,
        "gain_importance": gain_ranked,
        "shap_summary": shap_summary,
        "score_fixture_first_five_test_rows": fixture,
        "hardware": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": __import__("os").cpu_count(),
            "xgboost": xgb.__version__,
        },
        "wall_seconds": wall,
        "resampling": "none",
    }
    # The quality report is large and already on disk. Keep a short dataset pointer in the meta copy
    # that still retains split counts and the hash.
    meta["dataset"] = {
        "name": prepared["report"]["dataset_name"],
        "source_url": prepared["report"]["source_url"],
        "sha256": prepared["report"]["sha256"],
        "deduplication": prepared["report"]["deduplication"],
        "split": prepared["report"]["split"],
        "class_balance": prepared["report"]["class_balance"],
        "leakage_controls": prepared["report"]["leakage_controls"],
    }
    payload = _jsonable(meta)
    MODEL_META_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (version_dir / "model_meta.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    EXPERIMENT_LOG.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    CURRENT_JSON.write_text(
        json.dumps(
            {
                "model_version": model_version,
                "model_path": str(MODEL_UBJ.relative_to(ROOT)),
                "preprocessor_path": str(PREPROCESSOR_JSON.relative_to(ROOT)),
                "meta_path": str(MODEL_META_JSON.relative_to(ROOT)),
                "status": "champion",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps({
        "model_version": model_version,
        "threshold": payload["threshold"],
        "val_pr_auc": payload["validation_metrics"]["pr_auc"],
        "test_pr_auc": payload["test_metrics"]["pr_auc"],
        "test_cost": payload["test_metrics"]["financial_cost"],
        "test_cost_at_0_5": payload["conventional_0_5_test_metrics"]["financial_cost"]["total_cost"],
        "wall_seconds": wall,
    }, indent=2))
    return payload


if __name__ == "__main__":
    train()
