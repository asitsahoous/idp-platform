"""Fail-closed local model route selection for evaluation and runtime policy."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from idp_platform.evaluation.calibration import verify_calibration


def route_with_calibration(*, provider: str, model: str, calibration_digest: str | None, confidence: float | None,
                           calibration_report: dict[str, Any] | None = None, now: datetime | None = None) -> str:
    """A bare digest is not calibration: a verified, valid, fresh, model-matched report is required."""
    if provider == "fixture":
        return "fixture"
    if provider != "ollama" or not model or calibration_digest is None or len(calibration_digest) != 64:
        return "REVIEW_REQUIRED"
    if confidence is None or isinstance(confidence, bool) or not 0 <= confidence <= 1:
        return "REVIEW_REQUIRED"
    if calibration_report is None or calibration_report.get("report_sha256") != calibration_digest:
        return "REVIEW_REQUIRED"
    if verify_calibration(calibration_report, model_reference=model, now=now) is not None:
        return "REVIEW_REQUIRED"
    return "CALIBRATED_OLLAMA"
