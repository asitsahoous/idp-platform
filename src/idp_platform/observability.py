"""Structured JSON logging, request/run correlation and Prometheus-style metrics (M5.6).

Nothing here records document content, tokens or tenant identifiers in clear text.
Metric labels are bounded: route templates, methods and status classes only.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
from collections import defaultdict
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

_RUN_PATH = re.compile(r"/(?:runs|packages)/([0-9a-fA-F-]{36})")
_RESERVED = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + f".{int(record.msecs):03d}Z",
            "level": record.levelname, "logger": record.name, "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in _RESERVED and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, sort_keys=True)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(level.upper() if level.upper() in logging._nameToLevel else "INFO")
    if not any(isinstance(h.formatter, JsonFormatter) for h in root.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        root.handlers = [handler]


class Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._requests: dict[tuple[str, str, str], int] = defaultdict(int)
        self._duration: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0.0, 0])
        self._counters: dict[tuple[str, tuple[tuple[str, str], ...]], int] = defaultdict(int)

    def observe_request(self, method: str, route: str, status: int, seconds: float) -> None:
        with self._lock:
            self._requests[(method, route, f"{status // 100}xx")] += 1
            bucket = self._duration[(method, route)]
            bucket[0] += seconds
            bucket[1] += 1

    def increment(self, name: str, **labels: str) -> None:
        with self._lock:
            self._counters[(name, tuple(sorted(labels.items())))] += 1

    def render(self) -> str:
        lines = ["# TYPE idp_http_requests_total counter"]
        with self._lock:
            for (method, route, status), count in sorted(self._requests.items()):
                lines.append(f'idp_http_requests_total{{method="{method}",route="{route}",status="{status}"}} {count}')
            lines.append("# TYPE idp_http_request_duration_seconds summary")
            for (method, route), (total, count) in sorted(self._duration.items()):
                lines.append(f'idp_http_request_duration_seconds_sum{{method="{method}",route="{route}"}} {total:.6f}')
                lines.append(f'idp_http_request_duration_seconds_count{{method="{method}",route="{route}"}} {count}')
            for (name, labels), count in sorted(self._counters.items()):
                rendered = ",".join(f'{key}="{value}"' for key, value in labels)
                lines.append(f"{name}{{{rendered}}} {count}" if rendered else f"{name} {count}")
        return "\n".join(lines) + "\n"


METRICS = Metrics()
_log = logging.getLogger("idp_platform.request")


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            elapsed = time.perf_counter() - started
            route = getattr(request.scope.get("route"), "path", None) or "unmatched"
            METRICS.observe_request(request.method, route, status, elapsed)
            principal = getattr(request.state, "principal", None)
            tenant = getattr(principal, "tenant_id", None)
            match = _RUN_PATH.search(request.url.path)
            _log.info("request", extra={
                "request_id": getattr(request.state, "request_id", None), "method": request.method, "route": route,
                "status": status, "duration_ms": round(elapsed * 1000, 2),
                "run_id": match.group(1) if match else None,
                "tenant_hash": hashlib.sha256(tenant.encode()).hexdigest()[:12] if tenant else None,
            })
