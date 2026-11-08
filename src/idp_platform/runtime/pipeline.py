"""Explicit, resumable graph for schema-bound document processing."""

from __future__ import annotations

from collections.abc import Callable
import re
from typing import Any, NotRequired, Required, TypedDict

from jsonschema import Draft202012Validator
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from idp_platform.contracts.base import AcceptanceState, ExecutionStatus, GovernanceStatus
from idp_platform.contracts.domain import DomainHarness, ElementContract, RetryPolicy


AttemptExecutor = Callable[[str, dict[str, Any], Callable[[], dict[str, Any]]], dict[str, Any]]


class PipelineState(TypedDict, total=False):
    """Durable graph state with explicit overwrite-only channel semantics.

    This graph is sequential: each node emits a complete replacement for its
    collection-valued fields. It intentionally has no append reducer; one
    would duplicate attempts/rules whenever a checkpointed node replays.
    A future parallel graph must introduce a domain-specific reducer and
    idempotency identity for every concurrently written collection.
    """

    run_id: Required[str]
    type_snapshot: Required[dict[str, str]]
    execution_context: Required[dict[str, Any]]
    parse_artifact: Required[dict[str, Any]]
    schema: Required[dict[str, Any]]
    retry_policy: Required[RetryPolicy]
    element_contract: Required[ElementContract]
    source_artifact_id: Required[str]
    source_artifact_sha256: Required[str]
    extraction: NotRequired[dict[str, Any]]
    attempts: NotRequired[list[dict[str, Any]]]
    attempt_counts: NotRequired[dict[str, int]]
    retry_fields: NotRequired[list[str]]
    evidence_errors: NotRequired[list[str]]
    validation_errors: NotRequired[list[str]]
    rules: NotRequired[list[dict[str, Any]]]
    exception_fields: NotRequired[list[str]]
    acceptance_state: NotRequired[AcceptanceState]
    governance_status: NotRequired[GovernanceStatus]
    execution_status: NotRequired[ExecutionStatus]
    review_case_id: NotRequired[str]
    review_decision: NotRequired[dict[str, Any]]
    review_outcome: NotRequired[AcceptanceState]
    routing_decisions: NotRequired[list[dict[str, Any]]]
    manifest: NotRequired[dict[str, Any]]


def _json_schema(type_schema: dict[str, Any]) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    for field in type_schema["fields"]:
        field_type = field["type"]
        if field_type == "table":
            columns = {}
            for column in field["columns"]:
                kind = column["type"]
                columns[column["name"]] = {
                    "type": "integer" if kind == "integer" else "string",
                    **({"pattern": r"^-?\d+(?:\.\d+)?$"} if kind == "decimal" else {}),
                }
            schema = {
                "type": ["array", "null"],
                "items": {
                    "type": "object",
                    "properties": columns,
                    "required": list(columns),
                    "additionalProperties": False,
                },
            }
        elif field_type == "boolean":
            schema = {"type": ["boolean", "null"]}
        elif field_type == "enum":
            schema = {"type": ["string", "null"], "enum": [*field["values"], None]}
        elif field_type == "integer":
            schema = {"type": ["integer", "null"]}
        else:
            schema = {"type": ["string", "null"]}
            if field_type == "decimal":
                schema["pattern"] = r"^-?\d+(?:\.\d+)?$"
        properties[field["name"]] = schema
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _validate_values(state: PipelineState) -> list[str]:
    values = {
        field_id: field.get("normalized_value")
        for field_id, field in state["extraction"].items()
    }
    return [error.message for error in Draft202012Validator(_json_schema(state["schema"])).iter_errors(values)]


def _verify_evidence(state: PipelineState) -> list[str]:
    parse_artifact = state["parse_artifact"]
    declarations = {field["field_id"]: field for field in state["element_contract"]["fields"]}
    elements = {item["element_id"]: item for item in parse_artifact.get("elements", [])}
    pages = {item.get("page_number"): item for item in parse_artifact.get("pages", [])}
    errors: list[str] = []
    for field_id, field in state["extraction"].items():
        declaration = declarations.get(field_id)
        if declaration is None:
            errors.append(f"{field_id}: extraction emitted an undeclared element field")
        value = field.get("normalized_value")
        evidence = field.get("evidence", [])
        if value is None and not field.get("null_reason"):
            errors.append(f"{field_id}: null value is missing null_reason")
        if value is not None and declaration and declaration["evidence_required"] and not evidence:
            errors.append(f"{field_id}: non-null value has no evidence")
        for region in evidence:
            element = elements.get(region.get("element_id"))
            if element is None:
                errors.append(f"{field_id}: evidence references unknown element {region.get('element_id')}")
                continue
            page_number = region.get("page")
            page = pages.get(page_number)
            if page is None or page_number != element.get("page"):
                errors.append(f"{field_id}: evidence page does not match the source element")
                continue
            if not page.get("coordinate_system"):
                errors.append(f"{field_id}: source page has no coordinate system")
                continue
            bbox = region.get("bbox")
            element_bbox = element.get("bbox")
            if (
                not _valid_bbox(bbox)
                or not _valid_bbox(element_bbox)
                or bbox[2] > page.get("width", 0)
                or bbox[3] > page.get("height", 0)
            ):
                errors.append(f"{field_id}: evidence has an invalid bounding box")
                continue
            if not _overlaps(bbox, element_bbox):
                errors.append(f"{field_id}: evidence region does not overlap its source element")
            quote = region.get("quote")
            if not isinstance(quote, str) or not quote.strip():
                errors.append(f"{field_id}: evidence is missing its source quote")
            elif not _quote_is_in_element(quote, element):
                errors.append(f"{field_id}: evidence quote is not present in its source element")
    return errors


def _valid_bbox(bbox: Any) -> bool:
    return (
        isinstance(bbox, list)
        and len(bbox) == 4
        and all(isinstance(value, (int, float)) for value in bbox)
        and bbox[2] > bbox[0]
        and bbox[3] > bbox[1]
    )


def _overlaps(left: list[float], right: list[float]) -> bool:
    return left[0] < right[2] and right[0] < left[2] and left[1] < right[3] and right[1] < left[3]


def _quote_is_in_element(quote: str, element: dict[str, Any]) -> bool:
    """Verify normalized text against a canonical element source region."""
    candidates = [element.get("text", "")]
    candidates.extend(
        cell.get("text", "")
        for row in element.get("rows", [])
        for cell in row.get("cells", [])
    )
    candidates.extend(line.get("text", "") for line in element.get("lines", []))
    normalized_quote = _normalize_quote(quote)
    return any(normalized_quote in _normalize_quote(candidate) for candidate in candidates)


def _normalize_quote(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _next_retry_field(state: PipelineState) -> str | None:
    """Choose one eligible field deterministically from the pinned policy."""
    policy = state["retry_policy"]
    for field_id in sorted(set(state.get("retry_fields", []))):
        max_attempts = policy["field_max_attempts"].get(field_id, policy["default_max_attempts"])
        if state["attempt_counts"][field_id] < max_attempts:
            return field_id
    return None


def _review_routed_fields(state: PipelineState) -> set[str]:
    """Identify fields whose latest routing or calibration outcome requires human review."""
    latest: dict[str, dict[str, Any]] = {}
    for item in state.get("attempts", []):
        field_id = item.get("field_id")
        if isinstance(field_id, str) and field_id:
            latest[field_id] = item
    for item in state.get("routing_decisions", []):
        field_id = item.get("field_id")
        if isinstance(field_id, str) and field_id:
            latest[field_id] = item
    return {
        field_id
        for field_id, item in latest.items()
        if item.get("calibration_route") == "REVIEW_REQUIRED"
        or item.get("model_profile") == "REVIEW_REQUIRED"
    }


def package_recursion_limit(schema: dict[str, Any], retry_policy: RetryPolicy) -> int:
    """Allow the complete configured retry budget and the terminal graph path.

    The longest acyclic path has ten node executions, including the review
    path. Each retry adds retry/validate/verify; two extra steps cover graph
    input and termination bookkeeping. Recovery can use the same full bound.
    """
    max_retries = sum(
        retry_policy["field_max_attempts"].get(field["name"], retry_policy["default_max_attempts"]) - 1
        for field in schema["fields"]
    )
    return 12 + 3 * max_retries


def _merge_routing_decisions(
    existing: list[dict[str, Any]], incoming: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Merge routing decisions deterministically by (field_id, attempt) without dropping prior attempts."""
    merged: list[dict[str, Any]] = []
    seen: dict[tuple[Any, Any], int] = {}
    for item in (*existing, *incoming):
        key = (item.get("field_id"), item.get("attempt"))
        if key in seen:
            merged[seen[key]] = dict(item)
        else:
            seen[key] = len(merged)
            merged.append(dict(item))
    return merged


def build_package_graph(
    domain_harness: DomainHarness,
    checkpointer: Any = None,
    prepare_review_case: Callable[[str, list[str]], str] | None = None,
    execute_attempt: AttemptExecutor | None = None,
):
    """Build a bounded graph with an optional durable review interrupt.

    `prepare_review_case` performs the idempotent business-side effect before
    the graph reaches `interrupt`. The interrupt node itself remains pure so a
    LangGraph resume can safely re-enter it on the same checkpoint thread.
    """

    def _sync_harness(state: PipelineState, extra_errors: list[str] | None = None) -> None:
        if hasattr(domain_harness, "restore_state"):
            errors = list(state.get("evidence_errors", []))
            if extra_errors:
                errors.extend(extra_errors)
            domain_harness.restore_state(
                parse_artifact=state.get("parse_artifact"),
                routing_decisions=state.get("routing_decisions"),
                attempt_counts=state.get("attempt_counts"),
                evidence_errors=errors,
            )

    def extract(state: PipelineState) -> dict[str, Any]:
        if state["execution_context"].get("retry_policy") != state["retry_policy"]:
            raise ValueError("Graph retry policy does not match the pinned execution context")
        if state["execution_context"].get("element_contract") != state["element_contract"]:
            raise ValueError("Graph element contract does not match the pinned execution context")
        pinned_routing = state["execution_context"].get("routing_profile")
        if pinned_routing is not None and hasattr(domain_harness, "routing_profile"):
            from idp_platform.evaluation.routing import canonical_routing_profile_dict

            if canonical_routing_profile_dict(pinned_routing) != canonical_routing_profile_dict(
                domain_harness.routing_profile
            ):
                raise ValueError("Graph routing profile does not match the pinned execution context")
        def compute() -> dict[str, Any]:
            extraction = domain_harness.extract(state["parse_artifact"])
            attempts = domain_harness.initial_attempts(state["parse_artifact"])
            decisions = (
                domain_harness.routing_decisions()
                if hasattr(domain_harness, "routing_decisions")
                else []
            )
            return {
                "extraction": extraction,
                "attempts": attempts,
                "routing_decisions": decisions,
                # Extraction attempts every schema field, including fields
                # without a detailed fixture trace in the attempts list.
                "attempt_counts": {field["name"]: 1 for field in state["schema"]["fields"]},
                "execution_status": ExecutionStatus.RUNNING,
            }
        if execute_attempt is None:
            return compute()
        return execute_attempt(
            "extract:1",
            {
                "source_artifact_sha256": state["source_artifact_sha256"],
                "type_snapshot": state["type_snapshot"],
                "hint_set_sha256": state["execution_context"].get("hint_set_sha256") or "",
                "prompt_set_sha256": state["execution_context"].get("prompt_set_sha256") or "",
            },
            compute,
        )

    def validate(state: PipelineState) -> dict[str, Any]:
        return {"validation_errors": _validate_values(state)}

    def verify(state: PipelineState) -> dict[str, Any]:
        generic_errors = _verify_evidence(state)
        _sync_harness(state, generic_errors)
        if hasattr(domain_harness, "record_evidence_errors"):
            domain_harness.record_evidence_errors(generic_errors)
        domain_result = domain_harness.verify(
            state["parse_artifact"], state["extraction"]
        )
        declarations = {field["field_id"]: field for field in state["element_contract"]["fields"]}
        retry_fields = []
        for field_id in domain_result["retry_fields"]:
            declaration = declarations.get(field_id)
            if declaration is None:
                generic_errors.append(f"{field_id}: retry requested for an undeclared element field")
            elif not declaration["retry_eligible"]:
                generic_errors.append(f"{field_id}: retry requested but element contract is not retry_eligible")
            elif not (hasattr(domain_harness, "is_field_exhausted") and domain_harness.is_field_exhausted(field_id)):
                retry_fields.append(field_id)
        for error in generic_errors:
            field_id = error.split(":", 1)[0].strip() if ":" in error else ""
            declaration = declarations.get(field_id)
            if (
                declaration is not None
                and declaration["retry_eligible"]
                and field_id not in retry_fields
                and not (hasattr(domain_harness, "is_field_exhausted") and domain_harness.is_field_exhausted(field_id))
            ):
                retry_fields.append(field_id)
        all_errors = [*generic_errors, *domain_result["errors"]]
        return {
            "evidence_errors": all_errors,
            "retry_fields": retry_fields,
        }

    def retry(state: PipelineState) -> dict[str, Any]:
        _sync_harness(state)
        field_id = _next_retry_field(state)
        if field_id is None:
            raise ValueError("Retry was reached without an eligible field attempt")
        attempt_number = state["attempt_counts"][field_id] + 1
        operation_key = f"retry:{field_id}:{attempt_number}"
        def compute() -> dict[str, Any]:
            updated = domain_harness.retry(state["parse_artifact"], state["extraction"], field_id)
            new_attempt = {
                **domain_harness.retry_attempt(updated, field_id),
                # The graph owns logical attempt identity and numbering.
                "field_id": field_id,
                "attempt": attempt_number,
            }
            decisions = (
                _merge_routing_decisions(
                    state.get("routing_decisions", []), domain_harness.routing_decisions()
                )
                if hasattr(domain_harness, "routing_decisions")
                else state.get("routing_decisions", [])
            )
            return {
                "extraction": updated,
                "attempts": [*state["attempts"], new_attempt],
                "routing_decisions": decisions,
                "attempt_counts": {**state["attempt_counts"], field_id: attempt_number},
            }
        if execute_attempt is None:
            return compute()
        return execute_attempt(
            operation_key,
            {"field_id": field_id, "attempt": attempt_number, "extraction": state["extraction"]},
            compute,
        )

    def rules(state: PipelineState) -> dict[str, Any]:
        _sync_harness(state)
        return {
            "rules": domain_harness.apply_rules(
                state["extraction"], state["attempts"]
            )
        }

    def rollup(state: PipelineState) -> dict[str, Any]:
        if state.get("review_outcome"):
            return {
                "exception_fields": state["exception_fields"],
                "acceptance_state": state["review_outcome"],
                "governance_status": state.get(
                    "governance_status", GovernanceStatus.GOVERNED_COMPLETE
                ),
            }
        exception_fields = sorted(
            {rule["field_id"] for rule in state["rules"] if rule.get("result") == "exception"}
            | {
                error.split(":", 1)[0]
                for error in state.get("evidence_errors", [])
                if ":" in error
            }
            | _review_routed_fields(state)
        )
        if state.get("validation_errors"):
            exception_fields = sorted(set(exception_fields) | {"schema_validation"})
        return {
            "exception_fields": exception_fields,
            "acceptance_state": (
                AcceptanceState.PENDING_REVIEW if exception_fields else AcceptanceState.AUTO_ACCEPTED
            ),
            "governance_status": (
                GovernanceStatus.FAILED_VALIDATION
                if state.get("validation_errors")
                else GovernanceStatus.GOVERNED_COMPLETE
            ),
        }

    def manifest(state: PipelineState) -> dict[str, Any]:
        document = state["parse_artifact"]
        return {
            "manifest": {
                "manifest_version": "1",
                "pipeline_version": "m2.2",
                "run_id": state["run_id"],
                "type_snapshot": state["type_snapshot"],
                "execution_context": state["execution_context"],
                "element_contract": state["element_contract"],
                "parse_artifact_id": document.get("artifact_id"),
                "source_artifact_id": state["source_artifact_id"],
                "source_artifact_sha256": state["source_artifact_sha256"],
                "parsed_document_source_sha256": document.get("source_sha256"),
                "page_count": len(document.get("pages", [])),
                "parse_element_ids": [item["element_id"] for item in document.get("elements", [])],
                "extraction": state["extraction"],
                "attempts": state["attempts"],
                "routing_decisions": state.get("routing_decisions", []),
                "attempt_counts": state["attempt_counts"],
                "validation_errors": state.get("validation_errors", []),
                "evidence_errors": state.get("evidence_errors", []),
                "rules": state["rules"],
                "acceptance_state": state["acceptance_state"],
                "governance_status": state["governance_status"],
                "exception_fields": state["exception_fields"],
                "review_case_id": state.get("review_case_id"),
                "review_decision": state.get("review_decision"),
                "layout_signature": state.get("parse_artifact", {}).get("layout_signature"),
                "hinted_fields": sorted(
                    {
                        error.split(":", 1)[0]
                        for error in state.get("evidence_errors", [])
                        if "memory hint escalated this field" in error and ":" in error
                    }
                ),
            }
        }

    def prepare_review(state: PipelineState) -> dict[str, Any]:
        if prepare_review_case is None:
            raise RuntimeError("Review preparation was reached without a review-case port")
        review_case_id = prepare_review_case(state["run_id"], state["exception_fields"])
        return {
            "review_case_id": review_case_id,
            "execution_status": ExecutionStatus.WAITING_REVIEW,
        }

    def review_gate(state: PipelineState) -> dict[str, Any]:
        decision = interrupt(
            {
                "review_case_id": state["review_case_id"],
                "run_id": state["run_id"],
                "exception_fields": state["exception_fields"],
            }
        )
        if not isinstance(decision, dict):
            raise ValueError("Review resume payload must be an object")
        return {"review_decision": decision, "execution_status": ExecutionStatus.RUNNING}

    def apply_review(state: PipelineState) -> dict[str, Any]:
        action = state["review_decision"].get("action")
        if action == "ACCEPT_EXCEPTIONS":
            return {"review_outcome": AcceptanceState.ACCEPTED_AFTER_REVIEW}
        if action == "REJECT_PACKAGE":
            return {"review_outcome": AcceptanceState.REJECTED}
        raise ValueError(f"Unsupported review action: {action!r}")

    def after_validation(state: PipelineState) -> str:
        return "failed" if state.get("validation_errors") else "verify"

    def after_verification(state: PipelineState) -> str:
        return "retry" if _next_retry_field(state) is not None else "rules"

    def after_rollup(state: PipelineState) -> str:
        if state["acceptance_state"] == AcceptanceState.PENDING_REVIEW and prepare_review_case is not None:
            return "prepare_review"
        return "manifest"

    graph = StateGraph(PipelineState)
    graph.add_node("extract", extract)
    graph.add_node("validate", validate)
    graph.add_node("verify", verify)
    graph.add_node("retry", retry)
    graph.add_node("rules", rules)
    graph.add_node("rollup", rollup)
    graph.add_node("manifest", manifest)
    graph.add_node("failed", lambda state: {
        "rules": [{"rule_id": "schema_validation", "field_id": "schema_validation", "result": "exception"}],
        "exception_fields": ["schema_validation"],
        "acceptance_state": AcceptanceState.PENDING_REVIEW,
        "governance_status": GovernanceStatus.FAILED_VALIDATION,
    })
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "validate")
    graph.add_conditional_edges("validate", after_validation, {"failed": "failed", "verify": "verify"})
    graph.add_conditional_edges("verify", after_verification, {"retry": "retry", "rules": "rules"})
    graph.add_edge("retry", "validate")
    graph.add_edge("rules", "rollup")
    graph.add_edge("failed", "rollup")
    if prepare_review_case is None:
        graph.add_edge("rollup", "manifest")
    else:
        graph.add_node("prepare_review", prepare_review)
        graph.add_node("review_gate", review_gate)
        graph.add_node("apply_review", apply_review)
        graph.add_conditional_edges(
            "rollup",
            after_rollup,
            {"prepare_review": "prepare_review", "manifest": "manifest"},
        )
        graph.add_edge("prepare_review", "review_gate")
        graph.add_edge("review_gate", "apply_review")
        graph.add_edge("apply_review", "rollup")
    graph.add_edge("manifest", END)
    return graph.compile(checkpointer=checkpointer)
