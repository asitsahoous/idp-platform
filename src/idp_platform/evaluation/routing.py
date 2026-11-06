"""Fail-closed local model route selection for evaluation and runtime policy."""
from __future__ import annotations

def route_with_calibration(*, provider: str, model: str, calibration_digest: str | None, confidence: float | None) -> str:
    if provider == "fixture":
        return "fixture"
    if provider != "ollama" or not model or calibration_digest is None or len(calibration_digest) != 64:
        return "REVIEW_REQUIRED"
    if confidence is None or not 0 <= confidence <= 1:
        return "REVIEW_REQUIRED"
    return "CALIBRATED_OLLAMA"
