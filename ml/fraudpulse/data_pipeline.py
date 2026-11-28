"""Load, validate, deduplicate, and chronologically split the benchmark table.

One dataset only. No SMOTE and no rows synthesized into the training table.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from fraudpulse.constants import DATASET_NAME, DATASET_URL, RAW_COLUMNS, V_COLUMNS
from fraudpulse.preprocess import hour_cycle


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_raw(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = [column for column in RAW_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"dataset is missing columns: {missing}")
    df = df[RAW_COLUMNS].copy()
    df["Class"] = df["Class"].astype(int)
    return df


def validate_schema(df: pd.DataFrame) -> dict:
    nulls = {column: int(df[column].isna().sum()) for column in df.columns}
    classes = sorted(int(value) for value in df["Class"].unique())
    numeric_ok = all(np.issubdtype(df[column].dtype, np.number) for column in df.columns)
    return {
        "rows": int(len(df)),
        "columns": list(df.columns),
        "nulls": nulls,
        "null_total": int(sum(nulls.values())),
        "class_values": classes,
        "all_numeric": bool(numeric_ok),
        "dtypes": {column: str(df[column].dtype) for column in df.columns},
        "amount_min": float(df["Amount"].min()),
        "amount_max": float(df["Amount"].max()),
        "time_min": float(df["Time"].min()),
        "time_max": float(df["Time"].max()),
    }


def _model_key_frame(df: pd.DataFrame) -> pd.DataFrame:
    hour_sin, hour_cos = hour_cycle(df["Time"].to_numpy(dtype=float))
    data = {
        "log_amount": np.round(np.log1p(df["Amount"].to_numpy(dtype=float)), 6),
        "hour_sin": np.round(hour_sin, 6),
        "hour_cos": np.round(hour_cos, 6),
    }
    for column in V_COLUMNS:
        data[column] = np.round(df[column].to_numpy(dtype=float), 6)
    return pd.DataFrame(data, index=df.index)


def deduplicate(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Drop exact copies and repeated model vectors so they cannot cross splits.

    Label conflicts on the same model vector are removed entirely. Keeping one
    label would invent a ground truth.
    """
    ordered = df.sort_values(["Time"], kind="mergesort").reset_index(drop=True)
    exact_dups = int(ordered.duplicated(keep="first").sum())
    ordered = ordered.drop_duplicates(keep="first").reset_index(drop=True)
    key = _model_key_frame(ordered)
    key_columns = list(key.columns)
    nunique = key.assign(Class=ordered["Class"].to_numpy()).groupby(key_columns, sort=False)["Class"].transform("nunique")
    conflicts = int((nunique > 1).sum())
    keep_conflict = nunique.to_numpy() == 1
    kept = ordered.loc[keep_conflict].copy()
    kept_key = key.loc[keep_conflict]
    dup_mask = kept_key.duplicated(keep="first").to_numpy()
    vector_dups = int(dup_mask.sum())
    cleaned = kept.loc[~dup_mask].reset_index(drop=True)
    report = {
        "rows_before": int(len(df)),
        "exact_duplicate_rows_dropped": exact_dups,
        "label_conflict_rows_dropped": conflicts,
        "repeated_model_vectors_dropped": vector_dups,
        "rows_after": int(len(cleaned)),
        "policy": (
            "Sorted by Time. Exact duplicate rows dropped (keep earliest). "
            "Rows that share a model vector but disagree on Class are all dropped. "
            "Remaining repeated model vectors keep the earliest row only."
        ),
    }
    return cleaned, report


def chronological_split(df: pd.DataFrame, train_frac: float = 0.70, val_frac: float = 0.15) -> dict[str, pd.DataFrame]:
    ordered = df.sort_values(["Time"], kind="mergesort").reset_index(drop=True)
    n = len(ordered)
    i1 = int(n * train_frac)
    i2 = int(n * (train_frac + val_frac))
    parts = {
        "train": ordered.iloc[:i1].reset_index(drop=True),
        "val": ordered.iloc[i1:i2].reset_index(drop=True),
        "test": ordered.iloc[i2:].reset_index(drop=True),
    }
    if not (parts["train"]["Time"].max() <= parts["val"]["Time"].min() <= parts["val"]["Time"].max() <= parts["test"]["Time"].min()):
        raise RuntimeError("chronological split violated time order")
    return parts


def class_balance(df: pd.DataFrame) -> dict:
    positives = int((df["Class"] == 1).sum())
    total = int(len(df))
    return {
        "rows": total,
        "fraud": positives,
        "legitimate": total - positives,
        "fraud_rate": float(positives / total) if total else None,
    }


def eda_summaries(df: pd.DataFrame) -> dict:
    hour = (df["Time"].to_numpy(dtype=float) % 86400.0) / 3600.0
    hour_bin = np.floor(hour).astype(int)
    frame = pd.DataFrame({"hour": hour_bin, "Class": df["Class"].to_numpy(), "Amount": df["Amount"].to_numpy()})
    by_hour = (
        frame.groupby("hour")
        .agg(rows=("Class", "size"), fraud=("Class", "sum"), amount_mean=("Amount", "mean"))
        .reset_index()
    )
    amount = {}
    for label, name in [(0, "legitimate"), (1, "fraud")]:
        series = df.loc[df["Class"] == label, "Amount"]
        amount[name] = {
            "count": int(series.shape[0]),
            "mean": float(series.mean()) if len(series) else None,
            "median": float(series.median()) if len(series) else None,
            "p95": float(series.quantile(0.95)) if len(series) else None,
        }
    return {
        "amount_by_class": amount,
        "fraud_by_hour": [
            {
                "hour": int(row.hour),
                "rows": int(row.rows),
                "fraud": int(row.fraud),
                "fraud_rate": float(row.fraud / row.rows) if row.rows else None,
            }
            for row in by_hour.itertuples(index=False)
        ],
    }


def prepare_dataset(path: Path) -> dict:
    raw = load_raw(path)
    schema = validate_schema(raw)
    if schema["null_total"] != 0:
        raise ValueError("unexpected missing values; refusing to impute without a documented rule")
    if schema["class_values"] != [0, 1]:
        raise ValueError(f"unexpected class values: {schema['class_values']}")
    cleaned, dedup = deduplicate(raw)
    parts = chronological_split(cleaned)
    # Model-vector overlap across splits must be empty.
    overlap = {}
    keys = {name: set(map(tuple, np.round(_model_key_frame(part).to_numpy(), 6))) for name, part in parts.items()}
    overlap["train_val"] = len(keys["train"] & keys["val"])
    overlap["train_test"] = len(keys["train"] & keys["test"])
    overlap["val_test"] = len(keys["val"] & keys["test"])
    if any(overlap.values()):
        raise RuntimeError(f"duplicate model vectors crossed splits: {overlap}")
    report = {
        "dataset_name": DATASET_NAME,
        "source_url": DATASET_URL,
        "sha256": file_sha256(path),
        "schema": schema,
        "deduplication": dedup,
        "split": {
            "method": "chronological",
            "fractions": {"train": 0.70, "val": 0.15, "test": 0.15},
            "rationale": "The public file has a Time column in seconds. The split follows time order. It is not stratified, so prevalence can differ by period.",
            "overlap_model_vectors": overlap,
            "bounds": {
                name: {"time_min": float(part["Time"].min()), "time_max": float(part["Time"].max()), **class_balance(part)}
                for name, part in parts.items()
            },
        },
        "class_balance": class_balance(cleaned),
        "eda": eda_summaries(cleaned),
        "leakage_controls": [
            "Label Class is excluded from features.",
            "No chargeback, post-authorization, or target-derived fields exist in this file.",
            "Scaler statistics are fit later on the training split only.",
            "Thresholds are selected later on validation scores only.",
            "Duplicate model vectors cannot sit on both sides of a split.",
            "No SMOTE or other synthetic minority rows are added.",
        ],
    }
    return {"parts": parts, "report": report, "cleaned_rows": int(len(cleaned))}


def write_quality_report(report: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Data quality report",
        "",
        f"Dataset: {report['dataset_name']}",
        f"Source: {report['source_url']}",
        f"SHA-256: `{report['sha256']}`",
        "",
        "This file is generated by the pipeline. It is not a hand-written metric.",
        "",
        "## Schema",
        "",
        f"- Rows in the raw file: {report['schema']['rows']}",
        f"- Null cells: {report['schema']['null_total']}",
        f"- Class values: {report['schema']['class_values']}",
        f"- Time range (seconds): {report['schema']['time_min']} to {report['schema']['time_max']}",
        "",
        "## Deduplication",
        "",
        f"- {report['deduplication']['policy']}",
        f"- Exact duplicate rows dropped: {report['deduplication']['exact_duplicate_rows_dropped']}",
        f"- Label-conflict rows dropped: {report['deduplication']['label_conflict_rows_dropped']}",
        f"- Repeated model vectors dropped: {report['deduplication']['repeated_model_vectors_dropped']}",
        f"- Rows after cleaning: {report['deduplication']['rows_after']}",
        "",
        "## Chronological split",
        "",
    ]
    for name, bounds in report["split"]["bounds"].items():
        lines.append(
            f"- {name}: rows {bounds['rows']}, fraud {bounds['fraud']} ({bounds['fraud_rate']:.6f}), "
            f"time {bounds['time_min']}–{bounds['time_max']}"
        )
    lines += [
        "",
        f"Cross-split model-vector overlap: {report['split']['overlap_model_vectors']}",
        "",
        "## Leakage controls",
        "",
    ]
    for item in report["leakage_controls"]:
        lines.append(f"- {item}")
    lines.append("")
    path.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
