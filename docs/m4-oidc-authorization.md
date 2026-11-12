# M4 OIDC identity and authorization

> Canonical M4 overview: [m4-adjudication-flywheel-candidates.md](m4-adjudication-flywheel-candidates.md). This file is the identity increment.

Every `/v1/` request is authenticated before routing. The only tenant
authority is the validated JWT `tenant_id` claim. `X-Tenant-ID` is not a
route parameter and cannot change the request scope.

The verifier requires `exp`, `iss`, `aud`, `sub`, and `tenant_id`. In normal
operation, configure exactly one asymmetric trust source:

- `IDP_OIDC_PUBLIC_KEY_PEM` for a pinned RS256 public key; or
- `IDP_OIDC_JWKS_URL` for an RS256 OIDC JWKS endpoint.

`IDP_OIDC_TEST_MODE=true` is solely for local/test environments and requires
`IDP_OIDC_HS256_TEST_KEY`; it is rejected in any other environment. The
`mint_local_test_token` helper exists for deterministic development and test
issuance, not as a production issuer.

Corrections, review decisions, and candidate actions require a signed
`reviewer` or `admin` role. Reviewer identity is the signed `sub` claim.
Learning consent and candidate-generation permission are projected from the
signed `consent` and `permissions` claims; supplied body fields do not confer
authority. A correction requires exactly one recognized consent-state claim.

Validation covers invalid issuer, audience, signature, missing bearer token,
role denial, authenticated cross-tenant denial, and forged tenant-header
invariance. Existing data is still append-only; authentication cannot create a
direct runtime-rule, prompt, route, or model mutation path.
