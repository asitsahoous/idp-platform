"""Unit coverage for fail-closed OIDC principal validation."""
from __future__ import annotations

import unittest

import jwt

from idp_platform.auth import mint_local_test_token, require_role, validate_bearer


class AuthenticationTests(unittest.TestCase):
    key = "local-test-key-not-a-production-secret"
    issuer = "https://issuer.example.test"
    audience = "idp-platform"

    def _token(self, **overrides: object) -> str:
        claims = {
            "key": self.key, "issuer": self.issuer, "audience": self.audience,
            "subject": "reviewer-1", "tenant_id": "tenant-a", "roles": ["reviewer"],
        }
        claims.update(overrides)
        return mint_local_test_token(**claims)

    def _validate(self, token: str):
        return validate_bearer(token, key=self.key, issuer=self.issuer, audience=self.audience, algorithms=("HS256",))

    def test_valid_token_projects_only_signed_principal_claims(self):
        principal = self._validate(self._token(consent=["tenant_training_allowed"], permissions=["candidate_generation"]))
        self.assertEqual(principal.subject, "reviewer-1")
        self.assertEqual(principal.tenant_id, "tenant-a")
        self.assertEqual(principal.roles, frozenset({"reviewer"}))
        self.assertEqual(principal.permissions, frozenset({"candidate_generation"}))

    def test_wrong_issuer_audience_or_signature_fails_closed(self):
        for token in (
            self._token(issuer="https://other-issuer.example.test"),
            self._token(audience="other-audience"),
            mint_local_test_token(
                key="wrong-test-key-which-is-at-least-32-bytes",
                issuer=self.issuer, audience=self.audience, subject="r", tenant_id="t",
            ),
        ):
            with self.subTest(token=token[:12]), self.assertRaisesRegex(ValueError, "Invalid authentication token"):
                self._validate(token)

    def test_malformed_authorization_claims_fail_closed(self):
        token = self._token(roles=["reviewer", 3])
        with self.assertRaisesRegex(ValueError, "Invalid authentication claims"):
            self._validate(token)

    def test_role_denial_fails_closed(self):
        principal = self._validate(self._token(roles=["viewer"]))
        with self.assertRaisesRegex(Exception, "lacks required role"):
            require_role(principal, "reviewer")

