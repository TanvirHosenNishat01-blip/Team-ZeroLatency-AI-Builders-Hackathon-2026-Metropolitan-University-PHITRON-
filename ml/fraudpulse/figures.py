"""Charts from measured arrays. Titles say the split they came from."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

NAVY = "#0B1F33"
TEAL = "#0F766E"
AMBER = "#B45309"
RED = "#B42318"
SLATE = "#5C6B7A"


def _style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#D5DDE5",
            "axes.labelcolor": NAVY,
            "xtick.color": NAVY,
            "ytick.color": NAVY,
            "text.color": NAVY,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.size": 11,
        }
    )


def save_pr_roc(pr: dict, roc: dict, path: Path, title_suffix: str) -> None:
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2))
    axes[0].plot(pr["recall"], pr["precision"], color=TEAL, lw=2)
    axes[0].set_xlabel("Recall")
    axes[0].set_ylabel("Precision")
    axes[0].set_title(f"Precision-recall ({title_suffix})")
    axes[0].set_xlim(0, 1)
    axes[0].set_ylim(0, 1)
    axes[1].plot(roc["fpr"], roc["tpr"], color=NAVY, lw=2)
    axes[1].plot([0, 1], [0, 1], color=SLATE, lw=1, ls="--")
    axes[1].set_xlabel("False positive rate")
    axes[1].set_ylabel("True positive rate")
    axes[1].set_title(f"ROC ({title_suffix})")
    axes[1].set_xlim(0, 1)
    axes[1].set_ylim(0, 1)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def save_confusion(matrix: list, path: Path, title: str) -> None:
    _style()
    fig, ax = plt.subplots(figsize=(4.6, 4.2))
    data = np.asarray(matrix, dtype=float)
    image = ax.imshow(data, cmap="Blues")
    ax.set_xticks([0, 1], ["Pred legit", "Pred fraud"])
    ax.set_yticks([0, 1], ["Actual legit", "Actual fraud"])
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{int(data[i, j])}", ha="center", va="center", color=NAVY, fontsize=12)
    ax.set_title(title)
    fig.colorbar(image, ax=ax, fraction=0.046)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def save_threshold_cost(val_sweep: list, test_sweep: list, chosen: float, path: Path) -> None:
    _style()
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.plot([r["threshold"] for r in val_sweep], [r["total_cost"] for r in val_sweep], color=TEAL, lw=2, label="Validation (used to choose)")
    ax.plot([r["threshold"] for r in test_sweep], [r["total_cost"] for r in test_sweep], color=AMBER, lw=2, label="Test (not used to choose)")
    ax.axvline(chosen, color=RED, ls="--", lw=1, label=f"Chosen threshold {chosen:.4f}")
    ax.set_xlabel("Decision threshold")
    ax.set_ylabel("Total cost = 10·FN + 1·FP")
    ax.set_title("Threshold versus decision cost")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def save_model_comparison(rows: list[dict], path: Path) -> None:
    _style()
    fig, ax = plt.subplots(figsize=(8.4, 4.6))
    names = [row["name"] for row in rows]
    values = [row["pr_auc"] if row["pr_auc"] is not None else 0 for row in rows]
    colors = [TEAL if row.get("selected") else NAVY for row in rows]
    ax.barh(names[::-1], values[::-1], color=colors[::-1])
    ax.set_xlabel("Test PR-AUC (average precision)")
    ax.set_xlim(0, 1)
    ax.set_title("Model comparison on the untouched test split")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def save_calibration(prob_pred: list, prob_true: list, path: Path) -> None:
    _style()
    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    ax.plot([0, 1], [0, 1], color=SLATE, ls="--", lw=1, label="Ideal")
    ax.plot(prob_pred, prob_true, marker="o", color=TEAL, lw=2, label="Observed")
    ax.set_xlabel("Predicted fraud probability")
    ax.set_ylabel("Observed fraud fraction")
    ax.set_title("Calibration on the test split")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def save_importance(ranked: list[dict], path: Path, title: str, value_key: str) -> None:
    _style()
    top = ranked[:15]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh([row["feature"] for row in top][::-1], [row[value_key] for row in top][::-1], color=NAVY)
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def save_cost_bars(rows: list[dict], path: Path) -> None:
    _style()
    fig, ax = plt.subplots(figsize=(8, 4.4))
    ax.barh([row["name"] for row in rows][::-1], [row["total_cost"] for row in rows][::-1], color=TEAL)
    ax.set_xlabel("Test decision cost = 10·FN + 1·FP")
    ax.set_title("Cost on the untouched test split")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
