"""V4.2 Confidence Engine: calibration, exact Clopper-Pearson certification, and fail-closed policy.

Pure standard-library implementation so evaluation, certification, and runtime
shadow scoring have zero third-party numeric dependencies.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math
from typing import Any, Mapping, Sequence

EPS = 1e-6


def clip(p: float) -> float:
    return min(max(float(p), EPS), 1.0 - EPS)


def sigmoid(z: float) -> float:
    if z >= 0.0:
        ez = math.exp(-z)
        return 1.0 / (1.0 + ez)
    ez = math.exp(z)
    return ez / (1.0 + ez)


def logit(p: float) -> float:
    pc = clip(p)
    return math.log(pc / (1.0 - pc))


def brier(y: Sequence[int], p: Sequence[float]) -> float:
    if not y:
        return 0.0
    return sum((float(yi) - float(pi)) ** 2 for yi, pi in zip(y, p)) / len(y)


def calibration_metrics(y: Sequence[int], p: Sequence[float]) -> dict[str, Any]:
    if not y:
        return {}
    if len(y) != len(p):
        raise ValueError("y and p must have the same length")
    ys = [int(v) for v in y]
    ps: list[float] = []
    for v in p:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) or not 0.0 <= float(v) <= 1.0:
            raise ValueError("invalid score")
        ps.append(float(v))

    n = len(ys)
    ece = 0.0
    eoe = 0.0
    rows: list[list[Any]] = []
    for i in range(10):
        members = [
            (yi, pi)
            for yi, pi in zip(ys, ps)
            if min(int(pi * 10), 9) == i
        ]
        if members:
            c = sum(pi for _, pi in members) / len(members)
            a = sum(yi for yi, _ in members) / len(members)
            w = len(members) / n
            ece += w * abs(c - a)
            eoe += w * max(c - a, 0.0)
            rows.append([i, len(members), c, a])

    nll = -sum(
        yi * math.log(clip(pi)) + (1 - yi) * math.log(1.0 - clip(pi))
        for yi, pi in zip(ys, ps)
    ) / n
    tail = [(yi, pi) for yi, pi in zip(ys, ps) if pi >= 0.95]
    tail_n = len(tail)
    tail_errors = sum(1 - yi for yi, _ in tail)
    tail_gap = (
        (sum(pi for _, pi in tail) / tail_n) - (sum(yi for yi, _ in tail) / tail_n)
        if tail_n
        else None
    )
    return {
        "n": n,
        "accuracy": sum(ys) / n,
        "mean_score": sum(ps) / n,
        "ece": ece,
        "eoe": eoe,
        "brier": brier(ys, ps),
        "nll": nll,
        "tail_n": tail_n,
        "tail_errors": tail_errors,
        "tail_gap": tail_gap,
        "bins": rows,
    }


def _betacf(a: float, b: float, x: float) -> float:
    max_iter = 200
    eps = 3.0e-12
    fpmin = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def clopper_pearson_upper(k: int, n: int, alpha: float = 0.05) -> float:
    """Exact one-sided Clopper-Pearson upper bound: BetaQuantile(1 - alpha; k + 1, n - k)."""
    if (
        isinstance(k, bool)
        or isinstance(n, bool)
        or not isinstance(k, int)
        or not isinstance(n, int)
        or n < 0
        or k < 0
        or k > n
        or not (0.0 < alpha < 1.0)
    ):
        raise ValueError("invalid counts or alpha")
    if n == 0 or k == n:
        return 1.0
    if k == 0:
        return 1.0 - (alpha ** (1.0 / n))
    target = 1.0 - alpha
    lo, hi = 0.0, 1.0
    a, b = float(k + 1), float(n - k)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _regularized_incomplete_beta(a, b, mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


class LogisticEstimator:
    """L2-regularized logistic regression over standardized raw evidence features."""

    def __init__(self, l2: float = 1e-2, max_iter: int = 400, lr: float = 0.25) -> None:
        self.l2 = float(l2)
        self.max_iter = int(max_iter)
        self.lr = float(lr)
        self.scaler_mean: list[float] = []
        self.scaler_scale: list[float] = []
        self.coefficients: list[float] = []
        self.intercept: float = 0.0

    def fit(self, X: Sequence[Sequence[float]], y: Sequence[int]) -> "LogisticEstimator":
        if not X or len(X) != len(y):
            raise ValueError("X and y must be non-empty and same length")
        n = len(X)
        d = len(X[0])
        means = [sum(float(row[j]) for row in X) / n for j in range(d)]
        scales: list[float] = []
        for j in range(d):
            var = sum((float(row[j]) - means[j]) ** 2 for row in X) / n
            sd = math.sqrt(var)
            scales.append(sd if sd > 1e-12 else 1.0)
        Xs = [[(float(row[j]) - means[j]) / scales[j] for j in range(d)] for row in X]
        ys = [float(v) for v in y]

        w = [0.0] * d
        b = 0.0
        for _ in range(self.max_iter):
            grad_w = [0.0] * d
            grad_b = 0.0
            for xi, yi in zip(Xs, ys):
                z = b + sum(wj * xj for wj, xj in zip(w, xi))
                err = sigmoid(z) - yi
                grad_b += err
                for j in range(d):
                    grad_w[j] += err * xi[j]
            grad_b /= n
            for j in range(d):
                grad_w[j] = grad_w[j] / n + self.l2 * w[j]
                w[j] -= self.lr * grad_w[j]
            b -= self.lr * grad_b

        self.scaler_mean = means
        self.scaler_scale = scales
        self.coefficients = w
        self.intercept = b
        return self

    def predict_proba(self, X: Sequence[Sequence[float]]) -> list[float]:
        out: list[float] = []
        for row in X:
            z = self.intercept + sum(
                wj * ((float(xj) - mj) / sj)
                for wj, xj, mj, sj in zip(
                    self.coefficients, row, self.scaler_mean, self.scaler_scale
                )
            )
            out.append(clip(sigmoid(z)))
        return out


class ScalarCalibrator:
    """Monotone post-hoc calibrator: identity, platt (a>=0), beta (a,b>=0), or isotonic."""

    def __init__(self, kind: str) -> None:
        if kind not in ("identity", "platt", "beta", "isotonic"):
            raise ValueError(f"unsupported calibration method: {kind}")
        self.kind = kind
        self.params: list[float] = []
        self.isotonic_x: list[float] = []
        self.isotonic_y: list[float] = []

    def fit(self, p: Sequence[float], y: Sequence[int]) -> "ScalarCalibrator":
        ps = [clip(v) for v in p]
        ys = [float(v) for v in y]
        if self.kind == "identity":
            return self
        if len(set(ys)) < 2:
            raise ValueError("need both outcomes")
        n = len(ys)
        if self.kind in ("platt", "beta"):
            feats = (
                [[logit(pi)] for pi in ps]
                if self.kind == "platt"
                else [[math.log(pi), -math.log1p(-pi)] for pi in ps]
            )
            d = len(feats[0])
            w = [1.0] * d
            b = 0.0
            lr = 0.1
            for _ in range(600):
                gw = [0.0] * d
                gb = 0.0
                for xi, yi in zip(feats, ys):
                    z = b + sum(wj * xj for wj, xj in zip(w, xi))
                    err = sigmoid(z) - yi
                    gb += err
                    for j in range(d):
                        gw[j] += err * xi[j]
                gb /= n
                for j in range(d):
                    gw[j] = gw[j] / n + 2e-7 * w[j]
                    w[j] = max(0.0, w[j] - lr * gw[j])
                b -= lr * gb
            self.params = [*w, b]
        elif self.kind == "isotonic":
            # Pool Adjacent Violators Algorithm (PAVA)
            pairs = sorted(zip(ps, ys), key=lambda t: t[0])
            blocks: list[list[float]] = []  # [sum_y, count, min_x, max_x]
            for xi, yi in pairs:
                blocks.append([yi, 1.0, xi, xi])
                while len(blocks) >= 2 and (blocks[-2][0] / blocks[-2][1]) > (blocks[-1][0] / blocks[-1][1]):
                    b2 = blocks.pop()
                    b1 = blocks.pop()
                    blocks.append([b1[0] + b2[0], b1[1] + b2[1], b1[2], b2[3]])
            self.isotonic_x = [0.5 * (blk[2] + blk[3]) for blk in blocks]
            self.isotonic_y = [clip(blk[0] / blk[1]) for blk in blocks]
        return self

    def predict(self, p: Sequence[float]) -> list[float]:
        ps = [clip(v) for v in p]
        if self.kind == "identity":
            return ps
        if self.kind == "platt":
            a, b = self.params
            return [clip(sigmoid(a * logit(pi) + b)) for pi in ps]
        if self.kind == "beta":
            a, b, c = self.params
            return [clip(sigmoid(a * math.log(pi) - b * math.log1p(-pi) + c)) for pi in ps]
        # isotonic piecewise-linear interpolation with boundary clipping
        out: list[float] = []
        xs, ys = self.isotonic_x, self.isotonic_y
        for pi in ps:
            if pi <= xs[0]:
                out.append(ys[0])
            elif pi >= xs[-1]:
                out.append(ys[-1])
            else:
                for idx in range(len(xs) - 1):
                    if xs[idx] <= pi <= xs[idx + 1]:
                        span = xs[idx + 1] - xs[idx]
                        frac = (pi - xs[idx]) / span if span > 0 else 0.0
                        out.append(clip(ys[idx] + frac * (ys[idx + 1] - ys[idx])))
                        break
        return out


def choose_threshold(
    p: Sequence[float],
    y: Sequence[int],
    gate: Sequence[bool],
    epsilon: float = 0.01,
    alpha: float = 0.05,
) -> float | None:
    """Exploratory threshold tuning on TUNE split only; certification uses disjoint CERT."""
    gated = sorted({float(pi) for pi, gi in zip(p, gate) if gi})
    candidates = sorted({0.0, *gated, 1.0})
    best: float | None = None
    best_n = 0
    for t in candidates:
        accepted = [int(yi) for pi, yi, gi in zip(p, y, gate) if gi and float(pi) >= t]
        n = len(accepted)
        k = sum(1 - yi for yi in accepted)
        if n > best_n and clopper_pearson_upper(k, n, alpha) <= epsilon:
            best = float(t)
            best_n = n
    return best


def evaluate_policy(
    p: Sequence[float],
    y: Sequence[int],
    gate: Sequence[bool],
    threshold: float | None,
    alpha: float = 0.05,
) -> tuple[dict[str, Any], list[bool]]:
    mask = [
        bool(gi and threshold is not None and float(pi) >= threshold)
        for pi, gi in zip(p, gate)
    ]
    accepted = [int(yi) for yi, m in zip(y, mask) if m]
    n = len(accepted)
    k = sum(1 - yi for yi in accepted)
    total = len(y)
    return (
        {
            "total": total,
            "accepted": n,
            "errors": k,
            "risk": (k / n) if n else None,
            "upper": clopper_pearson_upper(k, n, alpha),
            "coverage": (n / total) if total else 0.0,
        },
        mask,
    )


@dataclass(frozen=True)
class Certificate:
    scope: str
    version: str
    threshold: float
    upper_risk: float
    epsilon: float
    expires_at: datetime
    enabled: bool


def certify_decision(
    *,
    score: Any,
    scope: str,
    version: str,
    certificate: Certificate | None,
    gates: Mapping[str, Any],
    required_gates: Sequence[str],
    now: datetime,
    kill_switch: bool = False,
) -> str:
    """Fail-closed policy gate; returns AUTO_ACCEPTED only when every check passes."""
    if kill_switch or certificate is None or not isinstance(certificate, Certificate):
        return "REVIEW"
    if (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not math.isfinite(float(score))
        or not 0.0 <= float(score) <= 1.0
    ):
        return "REVIEW"
    if certificate.scope != scope or certificate.version != version or not certificate.enabled:
        return "REVIEW"
    if now.tzinfo is None or certificate.expires_at.tzinfo is None or now >= certificate.expires_at:
        return "REVIEW"
    if (
        not all(
            math.isfinite(v) and 0.0 <= v <= 1.0
            for v in (certificate.threshold, certificate.upper_risk, certificate.epsilon)
        )
        or certificate.upper_risk > certificate.epsilon
    ):
        return "REVIEW"
    if not required_gates or not all(gates.get(k) is True for k in required_gates):
        return "REVIEW"
    return "AUTO_ACCEPTED" if float(score) >= certificate.threshold else "REVIEW"
