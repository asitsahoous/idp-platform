"""Phase E: OIDC/JWKS verification against a local JWKS stub, and static Compose validation.

Nothing here talks to an external identity provider or to Docker. See STATUS.md for what remains unverified.
"""
from __future__ import annotations

import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import jwt
try:
    import yaml
except ImportError:  # PyYAML is a transitive dependency only
    yaml = None
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from idp_platform.auth import principal_from_request

ROOT = Path(__file__).resolve().parent.parent
ISSUER, AUDIENCE = "https://idp.stub.test", "idp-platform"


def _key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _jwk(private, kid):
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    return {**jwk, "kid": kid, "use": "sig", "alg": "RS256"}


class _Stub:
    """A local JWKS endpoint whose key set can be changed (rotation) or taken down."""

    def __init__(self):
        self.keys = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"keys": stub.keys}).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/jwks.json"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        self.server.shutdown(); self.server.server_close()


def _request(settings, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    return SimpleNamespace(headers=headers, app=SimpleNamespace(state=SimpleNamespace(settings=settings)))


def _settings(**overrides):
    base = dict(env="local", oidc_test_mode=False, oidc_hs256_test_key=None, oidc_public_key_pem=None,
                oidc_jwks_url=None, oidc_issuer=ISSUER, oidc_audience=AUDIENCE)
    return SimpleNamespace(**{**base, **overrides})


def _token(private, kid="k1", **claims):
    now = int(time.time())
    body = {"iss": ISSUER, "aud": AUDIENCE, "sub": "user-1", "tenant_id": "tenant-a", "roles": ["reviewer"],
            "consent": ["TENANT_TRAINING_ALLOWED"], "permissions": [], "iat": now, "exp": now + 300, **claims}
    body = {k: v for k, v in body.items() if v is not None}
    return jwt.encode(body, private, algorithm="RS256", headers={"kid": kid})


class JwksStubTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private = _key()
        cls.stub = _Stub()
        cls.stub.keys = [_jwk(cls.private, "k1")]
        cls.settings = _settings(oidc_jwks_url=cls.stub.url)

    @classmethod
    def tearDownClass(cls):
        cls.stub.stop()

    def status(self, token, settings=None):
        try:
            principal_from_request(_request(settings or self.settings, token))
        except HTTPException as exc:
            return exc.status_code
        return 200

    def test_valid_token_yields_a_principal_from_claims_only(self):
        principal = principal_from_request(_request(self.settings, _token(self.private)))
        self.assertEqual((principal.subject, principal.tenant_id), ("user-1", "tenant-a"))
        self.assertEqual(principal.roles, frozenset({"reviewer"}))
        self.assertEqual(principal.consent, frozenset({"TENANT_TRAINING_ALLOWED"}))

    def test_invalid_tokens_are_refused(self):
        other = _key()
        past = int(time.time()) - 3600
        cases = {
            "expired": _token(self.private, exp=past, iat=past - 10),
            "wrong audience": _token(self.private, aud="someone-else"),
            "wrong issuer": _token(self.private, iss="https://evil.test"),
            "missing tenant": _token(self.private, tenant_id=None),
            "missing expiry": _token(self.private, exp=None),
            "signed by an unlisted key": _token(other),
            "unknown kid": _token(self.private, kid="nope"),
            "malformed claim": _token(self.private, roles="reviewer"),
        }
        for name, token in cases.items():
            self.assertEqual(self.status(token), 401, name)
        self.assertEqual(self.status(None), 401)
        self.assertEqual(self.status("not-a-jwt"), 401)

    def test_algorithm_confusion_and_none_are_refused(self):
        public_pem = self.private.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        now = int(time.time())
        claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "u", "tenant_id": "t", "exp": now + 300}
        # PyJWT refuses to mint this token, so build it by hand: HS256 signed with the PEM text as the secret.
        import base64, hashlib, hmac

        def b64(raw: bytes) -> bytes:
            return base64.urlsafe_b64encode(raw).rstrip(b"=")
        signing = b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": "k1"}).encode()) + b"." + b64(json.dumps(claims).encode())
        confused = (signing + b"." + b64(hmac.new(public_pem.encode(), signing, hashlib.sha256).digest())).decode()
        self.assertEqual(self.status(confused), 401)
        unsigned = jwt.encode(claims, None, algorithm="none", headers={"kid": "k1"})
        self.assertEqual(self.status(unsigned), 401)

    def test_key_rotation_is_picked_up_and_outage_fails_closed(self):
        rotated = _key()
        self.assertEqual(self.status(_token(rotated, kid="k2")), 401)  # not published yet
        self.stub.keys = [_jwk(self.private, "k1"), _jwk(rotated, "k2")]
        try:
            self.assertEqual(self.status(_token(rotated, kid="k2")), 200)
        finally:
            self.stub.keys = [_jwk(self.private, "k1")]
        dead = _Stub(); url = dead.url; dead.stop()
        self.assertEqual(self.status(_token(self.private), _settings(oidc_jwks_url=url)), 401)

    def test_verifier_configuration_is_exclusive_and_mandatory(self):
        self.assertEqual(self.status(_token(self.private), _settings()), 503)  # nothing configured
        both = _settings(oidc_jwks_url=self.stub.url, oidc_public_key_pem="x")
        self.assertEqual(self.status(_token(self.private), both), 503)
        # The symmetric test mode is unusable outside local/test.
        prod = _settings(env="production", oidc_test_mode=True, oidc_hs256_test_key="k" * 40)
        self.assertEqual(self.status("x", prod), 503)

    def test_a_static_public_key_path_works_too(self):
        pem = self.private.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        self.assertEqual(self.status(_token(self.private), _settings(oidc_public_key_pem=pem)), 200)


@unittest.skipIf(yaml is None, "PyYAML is not installed")
class ComposeStaticTests(unittest.TestCase):
    """Static checks only: Docker is not available here, so `docker compose config` was not run."""

    @classmethod
    def setUpClass(cls):
        cls.compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
        cls.services = cls.compose["services"]

    def test_expected_services_and_dependencies(self):
        self.assertEqual(set(self.services), {"postgres", "api", "worker", "ollama", "prometheus"})
        self.assertEqual(self.services["worker"]["depends_on"]["api"]["condition"], "service_healthy")
        self.assertEqual(self.services["api"]["depends_on"]["postgres"]["condition"], "service_healthy")
        for name in ("postgres", "api"):
            self.assertIn("healthcheck", self.services[name])
        self.assertIs(self.services["worker"]["environment"], self.services["worker"]["environment"])
        self.assertEqual(self.services["worker"]["environment"], self.services["api"]["environment"])

    def test_nothing_is_exposed_beyond_loopback_and_no_secret_is_committed(self):
        for name, service in self.services.items():
            for port in service.get("ports", []):
                self.assertTrue(str(port).startswith("127.0.0.1:"), (name, port))
        raw = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn("${IDP_POSTGRES_PASSWORD:?", raw)
        for marker in ("OPENAI", "ANTHROPIC", "GEMINI", "API_KEY", "sk-"):
            self.assertNotIn(marker, raw)
        self.assertNotIn("IDP_OIDC_TEST_MODE", raw)
        self.assertNotIn("HS256", raw)

    def test_oidc_verifier_is_required_not_defaulted(self):
        env = self.services["api"]["environment"]
        for name in ("IDP_OIDC_ISSUER", "IDP_OIDC_JWKS_URL"):
            self.assertIn(":?", env[name], name)
        self.assertEqual(env["LANGGRAPH_STRICT_MSGPACK"], "true")
        self.assertEqual(env["IDP_MODEL_PROVIDER"], "${IDP_MODEL_PROVIDER:-fixture}")  # local models only

    def test_referenced_files_and_image_hygiene(self):
        self.assertTrue((ROOT / "deploy" / "prometheus.yml").is_file())
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("uv sync --frozen", dockerfile)
        self.assertIn("USER idp", dockerfile)
        env_example = (ROOT / "deploy" / "compose.env.example").read_text(encoding="utf-8")
        for required in ("IDP_POSTGRES_PASSWORD", "IDP_OIDC_ISSUER", "IDP_OIDC_JWKS_URL"):
            self.assertIn(required, env_example)
        # Known gap, recorded rather than hidden: these two images float on :latest.
        floating = sorted(n for n, s in self.services.items() if str(s.get("image", "")).endswith(":latest"))
        self.assertEqual(floating, ["ollama", "prometheus"])


if __name__ == "__main__":
    unittest.main()
