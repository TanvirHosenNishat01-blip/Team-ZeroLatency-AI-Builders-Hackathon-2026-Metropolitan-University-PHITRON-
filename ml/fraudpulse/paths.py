"""Repository paths. Resolved from this file so scripts work from any cwd."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASETS = ROOT / "datasets"
DATASET_CSV = DATASETS / "creditcard.csv"
ARTIFACTS = ROOT / "artifacts"
FIGURES = ROOT / "reports" / "figures"
EXPERIMENTS = ROOT / "experiments"
DOCS = ROOT / "docs"

MODEL_UBJ = ARTIFACTS / "model.ubj"
PREPROCESSOR_JSON = ARTIFACTS / "preprocessor.json"
MODEL_META_JSON = ARTIFACTS / "model_meta.json"
EXPERIMENT_LOG = EXPERIMENTS / "experiment_log.json"
REFERENCE_NPZ = ARTIFACTS / "reference_drift.npz"
SHAP_BACKGROUND_NPZ = ARTIFACTS / "shap_background.npz"
SIM_FEATURES_NPZ = ARTIFACTS / "sim_pool_features.npz"
SIM_LABELS_NPY = ARTIFACTS / "sim_pool_labels.npy"
CURRENT_JSON = ARTIFACTS / "current.json"
