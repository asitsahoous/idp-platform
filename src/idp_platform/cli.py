"""Command line entry point for local IDP development."""

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

import uvicorn

from idp_platform.config import get_settings
from idp_platform.domains.registry import (
    domain_pack_path, resolve_domain_binding, resolve_element_snapshot_refs, resolve_retry_policy,
    resolve_routing_profile, resolve_type_snapshot,
)
from idp_platform.evaluation.scoring import score_manifest
from idp_platform.evaluation.runner import compare_fixture_and_local
from idp_platform.providers.model_gateway import OllamaModelGateway
from idp_platform.storage.artifact_store import LocalFilesystemArtifactStore
from idp_platform.storage.database import apply_migrations
from idp_platform.runtime.checkpointer import open_checkpointer
from idp_platform.runtime.graph_registry import current_graph_build
from idp_platform.providers.domain_harness import create_domain_harness
from idp_platform.runtime.pipeline import build_package_graph, package_recursion_limit


def main() -> None:
    parser = argparse.ArgumentParser(prog="idp")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="apply local PostgreSQL migrations")
    fixture = commands.add_parser("fixture-run", help="run a registered synthetic fixture")
    fixture.add_argument("--sector-id", default="trade_finance")
    fixture.add_argument("--document-type-id", default="bill_of_lading")
    fixture.add_argument("--type-version", default="v1")
    evaluate = commands.add_parser("fixture-score", help="score a fixture manifest against its independent expected output")
    evaluate.add_argument("manifest", type=Path)
    evaluate.add_argument("--output", type=Path, help="write the evaluation report as JSON")
    compare = commands.add_parser("fixture-compare-local", help="compare a fixture baseline with local Ollama; local output remains evaluation-only")
    compare.add_argument("manifest", type=Path)
    compare.add_argument("--output", type=Path)
    worker = commands.add_parser("worker", help="consume queued package executions")
    worker.add_argument("--once", action="store_true", help="process at most one queued package")
    worker.add_argument("--poll-interval", type=float, default=1.0)
    serve = commands.add_parser("serve", help="run the local API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    token = commands.add_parser("dev-token", help="mint a short-lived local test token (IDP_OIDC_TEST_MODE only)")
    token.add_argument("--tenant", default="local-tenant")
    token.add_argument("--subject", default="local-operator")
    token.add_argument("--roles", default="operator,reviewer,admin")
    token.add_argument("--consent", default="")
    token.add_argument("--permissions", default="")
    token.add_argument("--minutes", type=int, default=60)
    audit = commands.add_parser("audit-export", help="write a hash-chained governance audit export for one tenant")
    audit.add_argument("--tenant", required=True)
    audit.add_argument("--output", type=Path, required=True)
    audit.add_argument("--verify", action="store_true", help="re-verify an existing export file instead of writing one")
    recovery = commands.add_parser("recovery-report", help="read-only report of stale runs and unpublished outbox rows")
    recovery.add_argument("--tenant")
    recovery.add_argument("--stale-minutes", type=int, default=10)
    retention = commands.add_parser("retention-report", help="read-only report of records past their retention window")
    retention.add_argument("--tenant", required=True)
    args = parser.parse_args()
    settings = get_settings()

    if args.command == "migrate":
        applied = apply_migrations(settings.database_url)
        print("Applied: " + (", ".join(applied) if applied else "no pending migrations"))
    elif args.command == "fixture-run":
        _run_fixture(settings, args.sector_id, args.document_type_id, args.type_version)
    elif args.command == "fixture-score":
        _score_fixture(args.manifest, args.output)
    elif args.command == "fixture-compare-local":
        _compare_fixture_local(settings, args.manifest, args.output)
    elif args.command == "worker":
        from idp_platform.runtime.worker import LocalWorker

        local_worker = LocalWorker(settings)
        if args.once:
            print("processed" if local_worker.run_once() else "idle")
        else:
            local_worker.run_forever(args.poll_interval)
    elif args.command == "dev-token":
        if not (settings.oidc_test_mode and settings.env in {"local", "test"} and settings.oidc_hs256_test_key):
            raise SystemExit("dev-token requires IDP_ENV=local|test, IDP_OIDC_TEST_MODE=true and IDP_OIDC_HS256_TEST_KEY")
        from idp_platform.auth import mint_local_test_token

        split = lambda text: [item.strip() for item in text.split(",") if item.strip()]
        print(mint_local_test_token(
            key=settings.oidc_hs256_test_key, issuer=settings.oidc_issuer, audience=settings.oidc_audience,
            subject=args.subject, tenant_id=args.tenant, roles=split(args.roles), consent=split(args.consent),
            permissions=split(args.permissions), expires_in_seconds=max(1, args.minutes) * 60,
        ))
    elif args.command in {"audit-export", "recovery-report", "retention-report"}:
        _ops_command(settings, args)
    elif args.command == "serve":
        uvicorn.run("idp_platform.api.app:app", host=args.host, port=args.port, reload=False)


def _ops_command(settings, args) -> None:
    from idp_platform.storage.database import create_pool
    from idp_platform.storage.ops_repository import OpsRepository, verify_audit_chain

    if args.command == "audit-export" and args.verify:
        lines = args.output.read_text(encoding="utf-8").splitlines()
        ok = bool(lines) and verify_audit_chain(lines)
        print("audit chain valid" if ok else "audit chain INVALID")
        raise SystemExit(0 if ok else 1)
    pool = create_pool(settings.database_url)
    try:
        ops = OpsRepository(pool)
        if args.command == "audit-export":
            args.output.write_text("\n".join(ops.audit_export(args.tenant)) + "\n", encoding="utf-8")
            print(f"wrote {args.output}")
        elif args.command == "recovery-report":
            print(json.dumps(ops.recovery_report(args.tenant, stale_minutes=args.stale_minutes), indent=2, default=str))
        else:
            print(json.dumps(ops.retention_report(args.tenant), indent=2, default=str))
    finally:
        pool.close()


def _run_fixture(settings, sector_id: str, document_type_id: str, type_version: str) -> None:
    binding = resolve_domain_binding(sector_id, document_type_id, type_version)
    retry_policy = resolve_retry_policy(binding)
    routing_profile = resolve_routing_profile(binding)
    element_contract = binding.element_contract
    element_skill_snapshots, element_cell_snapshots = resolve_element_snapshot_refs(binding)
    pack = domain_pack_path(sector_id, document_type_id, type_version)
    parse_path = pack / binding.fixture_filename
    parse_bytes = parse_path.read_bytes()
    parse_artifact = json.loads(parse_bytes)
    schema = json.loads((pack / "schema.json").read_text(encoding="utf-8"))
    type_ref = resolve_type_snapshot(sector_id, document_type_id, type_version)
    graph_build = current_graph_build()
    run_id = str(uuid4())
    store = LocalFilesystemArtifactStore(settings.artifact_root)
    store.put(f"runs/{run_id}/parse_fixture.json", parse_bytes, "application/json")
    from idp_platform.runtime.layout_signature import layout_signature
    from idp_platform.runtime.prompt_assembly import assemble_prompt_set
    from idp_platform.storage.hint_repository import EMPTY_HINT_CATALOG_SHA256

    prompt_set = assemble_prompt_set(binding)
    parse_artifact = {**parse_artifact, "layout_signature": layout_signature(parse_artifact)}
    with open_checkpointer(settings.database_url) as checkpointer:
        graph = build_package_graph(
            create_domain_harness(binding, system_prompt=prompt_set.text), checkpointer
        )
        result = graph.invoke(
            {
                "run_id": run_id,
                "type_snapshot": {
                    "sector_id": type_ref.sector_id,
                    "document_type_id": type_ref.document_type_id,
                    "version": type_ref.version,
                    "digest": type_ref.digest,
                },
                "execution_context": {
                    "context_id": run_id,
                    "graph_version": graph_build.graph_version,
                    "graph_artifact_digest": graph_build.graph_artifact_digest,
                    "langgraph_version": graph_build.langgraph_version,
                    "state_schema_version": graph_build.state_schema_version,
                    "type_snapshot": {
                        "sector_id": type_ref.sector_id,
                        "document_type_id": type_ref.document_type_id,
                        "version": type_ref.version,
                        "digest": type_ref.digest,
                    },
                    "rules_version": binding.rules_version,
                    "model_registry_version": binding.model_registry_version,
                    "prompt_builder_version": binding.prompt_builder_version,
                    "retry_policy": retry_policy,
                    "element_contract": element_contract,
                    "routing_profile": asdict(routing_profile),
                    "element_skill_snapshots": [asdict(snapshot) for snapshot in element_skill_snapshots],
                    "element_cell_snapshots": [asdict(snapshot) for snapshot in element_cell_snapshots],
                    "prompt_set_sha256": prompt_set.sha256,
                    "hint_set_sha256": EMPTY_HINT_CATALOG_SHA256,
                },
                "parse_artifact": parse_artifact,
                "source_artifact_id": f"runs/{run_id}/parse_fixture.json",
                "source_artifact_sha256": hashlib.sha256(parse_bytes).hexdigest(),
                "schema": schema,
                "retry_policy": retry_policy,
                "element_contract": element_contract,
            },
            config={
                "configurable": {"thread_id": run_id},
                "recursion_limit": package_recursion_limit(schema, retry_policy),
            },
            durability="sync",
        )
    manifest = result["manifest"]
    manifest_bytes = json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")
    manifest_ref = store.put(f"runs/{run_id}/manifest.json", manifest_bytes, "application/json")
    print(json.dumps({
        "run_id": run_id,
        "acceptance_state": manifest["acceptance_state"],
        "governance_status": manifest["governance_status"],
        "exceptions": manifest["exception_fields"],
        "manifest_artifact": manifest_ref.artifact_id,
        "manifest_sha256": manifest_ref.sha256,
        "score_command": f"idp fixture-score {settings.artifact_root / manifest_ref.artifact_id}",
    }, indent=2))


def _score_fixture(manifest_path: Path, output_path: Path | None = None) -> None:
    if not manifest_path.exists():
        manifest_path = get_settings().artifact_root / manifest_path
    if not manifest_path.exists():
        raise SystemExit(f"Manifest not found: {manifest_path}")
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    type_snapshot = manifest.get("type_snapshot", {})
    binding = resolve_domain_binding(
        type_snapshot["sector_id"], type_snapshot["document_type_id"], type_snapshot["version"]
    )
    expected_path = domain_pack_path(
        binding.sector_id, binding.document_type_id, binding.version
    ) / binding.expected_filename
    expected_bytes = expected_path.read_bytes()
    expected = json.loads(expected_bytes)
    report = score_manifest(manifest, expected)
    report["manifest_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
    report["expected_fixture_sha256"] = hashlib.sha256(expected_bytes).hexdigest()
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


def _compare_fixture_local(settings, manifest_path: Path, output_path: Path | None = None) -> None:
    if not manifest_path.exists():
        manifest_path = settings.artifact_root / manifest_path
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    snapshot = manifest["type_snapshot"]
    binding = resolve_domain_binding(snapshot["sector_id"], snapshot["document_type_id"], snapshot["version"])
    expected = json.loads((domain_pack_path(binding.sector_id, binding.document_type_id, binding.version) / binding.expected_filename).read_text())
    report = compare_fixture_and_local(
        suite_id=f"held-out:{binding.sector_id}:{binding.document_type_id}:{binding.version}",
        fixture_manifest=manifest, expected=expected,
        configuration={"provider": "ollama", "model": settings.ollama_model, "base_url": settings.ollama_base_url},
        gateway=OllamaModelGateway(
            model=settings.ollama_model,
            structured_model=settings.ollama_structured_model,
            vision_model=settings.ollama_vision_model,
            base_url=settings.ollama_base_url,
        ),
    )
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
