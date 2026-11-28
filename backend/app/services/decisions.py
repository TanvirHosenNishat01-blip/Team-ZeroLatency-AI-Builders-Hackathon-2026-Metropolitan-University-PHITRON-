"""Map a score to a risk band. Only the cost threshold is optimized on validation.

Medium REVIEW is below that threshold: it is not a positive fraud decision and it
does not enter the investigation queue. High and critical do.
"""

from __future__ import annotations


def decide(score: float, config: dict) -> dict:
    threshold = float(config["decision_threshold"])
    review = threshold * float(config["review_multiplier"])
    critical = min(0.99, max(threshold + float(config["critical_gap"]), threshold * 2.0))
    if critical <= threshold:
        critical = min(0.999, threshold + 1e-4)
    if score < review:
        risk, recommendation, admit = "low", "APPROVE", False
    elif score < threshold:
        risk, recommendation, admit = "medium", "REVIEW", False
    elif score < critical:
        risk, recommendation, admit = "high", "REVIEW", True
    else:
        risk, recommendation, admit = "critical", "DECLINE", True
    return {
        "risk_level": risk,
        "recommendation": recommendation,
        "admit": admit,
        "threshold": threshold,
        "review_threshold": review,
        "critical_threshold": critical,
    }
