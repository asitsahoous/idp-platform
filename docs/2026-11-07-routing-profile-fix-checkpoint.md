# Routing profile pin fix checkpoint — 2026-11-07

Branch: `cursor/fix-routing-profile-pin-ebaf` (merge to `main`).

## Problem

Graph `extract` raised `Graph routing profile does not match the pinned execution
context` while the worker pin gate passed. Pinned profiles stored in PostgreSQL
JSONB used `field_consequence_class: []`; live `asdict(RoutingProfile)` used `()`.

## Fix

- `canonical_routing_profile_dict()` in `src/idp_platform/evaluation/routing.py`
- `pipeline.py` and `worker.py` both use it for pin equality

## Verification

```bash
uv run python scripts/run_m0_acceptance.py   # 44 tests OK
uv run python -m unittest tests.test_complexity_routing.ComplexityRoutingTests.test_canonical_routing_profile_dict_matches_jsonb_pins
```

GitHub: [asitsahoous/idp-platform](https://github.com/asitsahoous/idp-platform) — CI
`m0-acceptance` should pass after merge.

## Next (not in this change)

Iron Mountain Studio (`docs/iron-mountain-studio-build-plan.md`), continual-learning
gaps (`DOCUMENT_TYPE` migration, improvement ledger), Compose/OIDC proof drills.
