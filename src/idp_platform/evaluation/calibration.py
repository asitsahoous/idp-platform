"""Server-computed confidence calibration reports for model-backed routes.

A report is evidence, not a switch: it can only *permit* a route to be considered
(``CALIBRATED_OLLAMA``, still evaluation-only). Anything missing, unverifiable,
too small, miscalibrated or stale means REVIEW_REQUIRED.
"""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any, Iterable

MIN_SAMPLES = 50
MAX_ECE = 0.10
MAX_AGE_DAYS = 30
BINS = 10


def _digest(body: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def build_calibration_report(
    samples: Iterable[tuple[float, bool]],
    *,
    model_reference: str,
    model_profile: str | None = None,
    calibrated_at: datetime | None = None,
) -> dict[str, Any]:
    pairs = []
    for confidence, correct in samples:
        if not isinstance(correct, bool) or isinstance(confidence, bool) or not isinstance(confidence, (int, float)) \
                or not 0.0 <= float(confidence) <= 1.0:
            raise ValueError("Each calibration sample needs confidence in [0,1] and a boolean correctness")
        pairs.append((float(confidence), correct))
    if not model_reference:
        raise ValueError("model_reference is required")
    if model_profile is not None and (not isinstance(model_profile, str) or not model_profile):
        raise ValueError("model_profile must be a non-empty string when provided")
    bins: list[dict[str, Any]] = []
    ece = 0.0
    for index in range(BINS):
        low, high = index / BINS, (index + 1) / BINS
        members = [(c, ok) for c, ok in pairs if (low <= c < high) or (index == BINS - 1 and c == 1.0)]
        if not members:
            continue
        mean_conf = sum(c for c, _ in members) / len(members)
        accuracy = sum(1 for _, ok in members if ok) / len(members)
        ece += len(members) / len(pairs) * abs(mean_conf - accuracy)
        bins.append({"low": low, "high": high, "n": len(members), "mean_confidence": round(mean_conf, 6),
                     "accuracy": round(accuracy, 6)})
    ece = round(ece, 6) if pairs else None
    status = ("INSUFFICIENT_SAMPLES" if len(pairs) < MIN_SAMPLES
              else "MISCALIBRATED" if ece > MAX_ECE else "VALID")
    when = (calibrated_at or datetime.now(UTC)).astimezone(UTC).isoformat()
    body = {"schema": "idp.calibration/1", "model_reference": model_reference, "n": len(pairs), "ece": ece,
            "bins": bins, "status": status, "calibrated_at": when,
            "limits": {"min_samples": MIN_SAMPLES, "max_ece": MAX_ECE, "max_age_days": MAX_AGE_DAYS}}
    if model_profile is not None:
        body["model_profile"] = model_profile
    return {**body, "report_sha256": _digest(body)}


def verify_calibration(
    report: Any,
    *,
    model_reference: str,
    model_profile: str | None = None,
    now: datetime | None = None,
) -> str | None:
    """Return None when the report may support a route, else a short denial reason."""
    if not isinstance(report, dict) or "report_sha256" not in report:
        return "calibration_missing"
    body = {k: v for k, v in report.items() if k != "report_sha256"}
    if _digest(body) != report["report_sha256"]:
        return "calibration_digest_mismatch"
    if report.get("model_reference") != model_reference:
        return "calibration_model_mismatch"
    if model_profile is not None and "model_profile" in report and report.get("model_profile") != model_profile:
        return "calibration_profile_mismatch"
    if "model_profile" in report and model_profile is not None and report.get("model_profile") != model_profile:
        return "calibration_profile_mismatch"
    if report.get("status") != "VALID":
        return f"calibration_{str(report.get('status')).lower()}"
    try:
        age = (now or datetime.now(UTC)) - datetime.fromisoformat(report["calibrated_at"])
    except (KeyError, ValueError):
        return "calibration_timestamp_invalid"
    if age > timedelta(days=MAX_AGE_DAYS):
        return "calibration_stale"
    return None
