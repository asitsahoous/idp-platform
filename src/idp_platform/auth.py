"""Fail-closed OIDC JWT authentication and authorization boundaries.

Tenant, reviewer, consent and permission information is accepted only from a
validated token. Request headers and request bodies are never authorities.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Iterable

import jwt
from fastapi import HTTPException, Request


@dataclass(frozen=True, slots=True)
class Principal:
    """Authenticated identity and immutable authorization claims."""

    subject: str
    tenant_id: str
    roles: frozenset[str]
    consent: frozenset[str]
    permissions: frozenset[str]


def _claim_set(claims: dict[str, Any], name: str) -> frozenset[str]:
    value = claims.get(name, [])
    if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
        raise ValueError("Invalid authentication claims")
    return frozenset(value)


def validate_bearer(
    token: str, *, key: str | Any, issuer: str, audience: str, algorithms: Iterable[str],
) -> Principal:
    """Validate a signed, expiring OIDC token and project trusted claims."""
    try:
        claims = jwt.decode(
            token, key, algorithms=list(algorithms), issuer=issuer, audience=audience,
            options={"require": ["exp", "iss", "aud", "sub", "tenant_id"]},
        )
    except jwt.PyJWTError as exc:
        raise ValueError("Invalid authentication token") from exc
    subject, tenant = claims.get("sub"), claims.get("tenant_id")
    if (
        not isinstance(subject, str) or not subject or len(subject) > 200
        or not isinstance(tenant, str) or not tenant or len(tenant) > 120
    ):
        raise ValueError("Invalid authentication claims")
    return Principal(
        subject, tenant, _claim_set(claims, "roles"), _claim_set(claims, "consent"),
        _claim_set(claims, "permissions"),
    )


def _verifier_for_request(request: Request, token: str) -> tuple[str | Any, tuple[str, ...]]:
    settings = request.app.state.settings
    # The only symmetric path is deliberately explicit and restricted to local
    # development/tests. It cannot silently become a production trust source.
    if settings.oidc_test_mode:
        if settings.env not in {"local", "test"} or not settings.oidc_hs256_test_key:
            raise HTTPException(503, "Local test OIDC verifier is not configured")
        return settings.oidc_hs256_test_key, ("HS256",)
    configured = sum(value is not None for value in (settings.oidc_public_key_pem, settings.oidc_jwks_url))
    if configured != 1:
        raise HTTPException(503, "OIDC verifier is not configured")
    if settings.oidc_public_key_pem:
        return settings.oidc_public_key_pem, ("RS256",)
    try:
        return jwt.PyJWKClient(settings.oidc_jwks_url).get_signing_key_from_jwt(token).key, ("RS256",)
    except jwt.PyJWTError as exc:
        raise HTTPException(401, "Invalid authentication token") from exc


def principal_from_request(request: Request) -> Principal:
    """Extract a principal from an Authorization bearer token, or fail closed."""
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(401, "Bearer authentication is required")
    key, algorithms = _verifier_for_request(request, token.strip())
    try:
        return validate_bearer(
            token.strip(), key=key, issuer=request.app.state.settings.oidc_issuer,
            audience=request.app.state.settings.oidc_audience, algorithms=algorithms,
        )
    except ValueError as exc:
        raise HTTPException(401, str(exc)) from exc


def require_role(principal: Principal, *allowed: str) -> None:
    """Fail closed unless the verified principal has an allowed role."""
    if not principal.roles.intersection(allowed):
        raise HTTPException(403, "Principal lacks required role")


def mint_local_test_token(
    *, key: str, issuer: str, audience: str, subject: str, tenant_id: str,
    roles: Iterable[str] = (), consent: Iterable[str] = (), permissions: Iterable[str] = (),
    expires_in_seconds: int = 300,
) -> str:
    """Deterministic-development issuer helper; never configure it in production."""
    now = datetime.now(UTC)
    return jwt.encode({
        "iss": issuer, "aud": audience, "sub": subject, "tenant_id": tenant_id,
        "roles": list(roles), "consent": list(consent), "permissions": list(permissions), "iat": now,
        "exp": now + timedelta(seconds=expires_in_seconds),
    }, key, algorithm="HS256")
