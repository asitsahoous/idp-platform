"""Normalize local provider telemetry for immutable evaluation attempts."""
from __future__ import annotations
from typing import Any

def model_attempt(*, provider: str, model_reference: str, route: str, latency_ms: int, usage: dict[str, str], configuration_pin: str) -> dict[str, Any]:
    tokens = sum(int(usage.get(key, "0")) for key in ("prompt_eval_count", "eval_count"))
    return {"provider": provider, "model_reference": model_reference, "route": route, "latency_ms": latency_ms, "token_estimate": tokens, "cost_estimate": "0", "configuration_pin": configuration_pin}
