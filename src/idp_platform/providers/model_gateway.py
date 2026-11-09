"""Model gateway boundary and local Ollama adapter.

Production nodes depend on this interface rather than a vendor SDK. The first
implementation will be deterministic and fixture-backed.
"""

from dataclasses import dataclass, field
import json
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from idp_platform.config import default_ollama_model


@dataclass(frozen=True, slots=True)
class ModelRequest:
    request_id: str
    idempotency_key: str
    model_profile: str
    prompt_version: str
    input: dict[str, Any]
    output_schema: dict[str, Any] = field(default_factory=dict)
    system_prompt: str = ""


@dataclass(frozen=True, slots=True)
class ModelResponse:
    request_id: str
    model_profile: str
    output: dict[str, Any]
    usage: dict[str, str]
    provider_reference: str


class ModelGateway(Protocol):
    def invoke(self, request: ModelRequest) -> ModelResponse: ...


def resolve_ollama_model_tag(
    model_profile: str,
    *,
    default_model: str,
    structured_model: str | None = None,
    vision_model: str | None = None,
) -> str:
    """Map routing tier profiles to distinct local Ollama tags when configured."""
    tags = {
        "local-ollama-structured-v1": structured_model,
        "local-ollama-vision-v1": vision_model,
    }
    mapped = tags.get(model_profile)
    if mapped:
        return mapped
    return default_model


@dataclass(frozen=True, slots=True)
class OllamaModelGateway:
    """Call a local Ollama service and require a JSON-shaped response.

    This adapter deliberately accepts loopback endpoints only. A hosted
    provider needs a separate adapter and an explicit data-handling decision.
    Request idempotency must be reserved and deduplicated in the execution
    ledger before this transport is called; Ollama's local chat endpoint does
    not provide that business guarantee.
    """

    model: str = field(default_factory=default_ollama_model)
    structured_model: str | None = None
    vision_model: str | None = None
    base_url: str = "http://localhost:11434"
    timeout_seconds: float = 180.0
    num_predict: int = 1024

    def __post_init__(self) -> None:
        host = urlsplit(self.base_url).hostname
        if host not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("OllamaModelGateway accepts loopback URLs only")

    def invoke(self, request: ModelRequest) -> ModelResponse:
        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append(
            {
                "role": "user",
                "content": json.dumps(request.input, ensure_ascii=False, sort_keys=True),
            }
        )
        model_tag = resolve_ollama_model_tag(
            request.model_profile,
            default_model=self.model,
            structured_model=self.structured_model,
            vision_model=self.vision_model,
        )
        payload: dict[str, Any] = {
            "model": model_tag,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {"temperature": 0, "num_predict": self.num_predict},
            "format": request.output_schema or "json",
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        endpoint = f"{self.base_url.rstrip('/')}/api/chat"
        http_request = Request(
            endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(http_request, timeout=self.timeout_seconds) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Ollama returned HTTP {exc.code}: {detail}") from exc
        except URLError as exc:
            raise RuntimeError(
                f"Could not reach local Ollama at {endpoint}: {exc.reason}"
            ) from exc

        done_reason = result.get("done_reason")
        content = result.get("message", {}).get("content", "")
        try:
            output = json.loads(content)
        except (TypeError, json.JSONDecodeError) as exc:
            if done_reason == "length":
                raise ValueError(
                    "Ollama response truncated at token limit (done_reason=length)"
                ) from exc
            raise ValueError("Ollama returned content that is not valid JSON") from exc
        if not isinstance(output, dict):
            raise ValueError("Ollama output must be a JSON object")

        usage = {
            key: str(result[key])
            for key in ("prompt_eval_count", "eval_count")
            if key in result
        }
        model_name = result.get("model", self.model)
        return ModelResponse(
            request_id=request.request_id,
            model_profile=request.model_profile,
            output=output,
            usage=usage,
            provider_reference=f"ollama:{model_name}",
        )

