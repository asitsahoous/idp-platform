"""Portable, non-pickle score artifacts (idp.score-artifact/1).

Offline/shadow only unless separately approved. Trust must come from a signed,
authorized registry out of band — never a self-reported digest.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Mapping, Sequence

from idp_platform.evaluation.confidence_engine import (
    LogisticEstimator,
    ScalarCalibrator,
    clip,
    logit,
    sigmoid,
)
from idp_platform.evaluation.confidence_signals import (
    Candidate,
    attach_score,
    valid_probability,
)


def artifact_digest(body: Mapping[str, Any]) -> str:
    payload = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def export_score_artifact(
    model: LogisticEstimator,
    calibrator: ScalarCalibrator,
    winner: str,
    features: Sequence[str],
    scopes: Sequence[str],
    certificates: Mapping[str, Any],
) -> dict[str, Any]:
    name, kind = winner.split(":", 1)
    body: dict[str, Any] = {
        "schema": "idp.score-artifact/1",
        "evaluation_only": True,
        "source": name,
        "method": kind,
        "features": list(features),
        "scopes": list(scopes),
        "scaler_mean": list(model.scaler_mean),
        "scaler_scale": list(model.scaler_scale),
        "coefficients": list(model.coefficients),
        "intercept": float(model.intercept),
        "certificates": dict(certificates),
    }
    if kind in ("platt", "beta"):
        body["calibrator_params"] = list(calibrator.params)
    elif kind == "isotonic":
        body["isotonic_x"] = list(calibrator.isotonic_x)
        body["isotonic_y"] = list(calibrator.isotonic_y)
    return {"body": body, "sha256": artifact_digest(body)}


def score_artifact(
    artifact: Mapping[str, Any],
    trusted_digest: str,
    scope: str,
    features: Mapping[str, Any],
    candidate: Candidate,
) -> dict[str, Any]:
    """Return a candidate-bound probability in SHADOW_ONLY mode. Never auto-accepts."""
    body = artifact["body"]
    digest = artifact_digest(body)
    if (
        digest != trusted_digest
        or digest != artifact.get("sha256")
        or body.get("schema") != "idp.score-artifact/1"
    ):
        raise ValueError("artifact integrity or schema mismatch")
    if scope not in body["scopes"]:
        raise ValueError("unregistered scope")
    if not isinstance(candidate, Candidate):
        raise ValueError("invalid candidate")
    expected = candidate.route + ("|" + candidate.field if candidate.field is not None else "")
    if scope != expected:
        raise ValueError("candidate scope mismatch")
    if set(features) != set(body["features"]):
        raise ValueError("capability profile mismatch")
    for k in body["features"]:
        v = features[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
            raise ValueError(f"invalid feature: {k}")

    if body["source"] == "learned":
        x = [float(features[k]) for k in body["features"]] + [
            1.0 if scope == s else 0.0 for s in body["scopes"]
        ]
        z = float(body["intercept"]) + sum(
            coef * ((xi - mean) / scale)
            for coef, xi, mean, scale in zip(
                body["coefficients"], x, body["scaler_mean"], body["scaler_scale"]
            )
        )
        s = float(sigmoid(z))
    else:
        raw = features[body["source"]]
        if not valid_probability(raw):
            raise ValueError("invalid scalar score")
        s = float(raw)

    s = clip(s)
    kind = body["method"]
    if kind == "identity":
        q = s
    elif kind == "platt":
        a, b = body["calibrator_params"]
        q = sigmoid(a * logit(s) + b)
    elif kind == "beta":
        a, b, c = body["calibrator_params"]
        q = sigmoid(a * math.log(s) - b * math.log1p(-s) + c)
    elif kind == "isotonic":
        xs, ys = body["isotonic_x"], body["isotonic_y"]
        if s <= xs[0]:
            q = ys[0]
        elif s >= xs[-1]:
            q = ys[-1]
        else:
            q = ys[-1]
            for idx in range(len(xs) - 1):
                if xs[idx] <= s <= xs[idx + 1]:
                    span = xs[idx + 1] - xs[idx]
                    frac = (s - xs[idx]) / span if span > 0 else 0.0
                    q = ys[idx] + frac * (ys[idx + 1] - ys[idx])
                    break
    else:
        raise ValueError(f"unsupported calibration method: {kind}")

    return attach_score(candidate, clip(q)) | {
        "artifact_digest": digest,
        "scope": scope,
        "disposition": "SHADOW_ONLY",
    }
