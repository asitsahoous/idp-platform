CREATE TABLE field_occurrences (
    occurrence_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    document_id TEXT NOT NULL,
    field_id TEXT NOT NULL,
    element_type TEXT NOT NULL,
    original_value JSONB,
    evidence_regions JSONB NOT NULL CHECK (jsonb_typeof(evidence_regions)='array' AND jsonb_array_length(evidence_regions)>0),
    provenance JSONB NOT NULL CHECK (jsonb_typeof(provenance)='object' AND provenance <> '{}'::jsonb),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE TABLE field_review_decisions (
    field_decision_id UUID PRIMARY KEY,
    occurrence_id UUID NOT NULL REFERENCES field_occurrences(occurrence_id),
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('ACCEPT','CORRECT','ABSTAIN','ESCALATE')),
    corrected_value JSONB,
    reason_code TEXT NOT NULL,
    reviewer_id TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    CHECK ((action='CORRECT' AND corrected_value IS NOT NULL) OR (action<>'CORRECT' AND corrected_value IS NULL))
);

CREATE TABLE field_adjudications (
    adjudication_id UUID PRIMARY KEY,
    field_decision_id UUID NOT NULL REFERENCES field_review_decisions(field_decision_id),
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('GOLD','REVIEWED','WEAK','EXCLUDED','CONFLICTED')),
    adjudicator_id TEXT NOT NULL,
    rationale_code TEXT NOT NULL,
    adjudicated_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX field_occurrences_review_idx ON field_occurrences(tenant_id, run_id, created_at);
CREATE INDEX field_review_decisions_occurrence_idx ON field_review_decisions(tenant_id, occurrence_id, created_at);

CREATE OR REPLACE FUNCTION reject_field_review_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION '% is append-only', TG_TABLE_NAME; END;
$$;
CREATE TRIGGER field_occurrences_no_mutation BEFORE UPDATE OR DELETE ON field_occurrences
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER field_review_decisions_no_mutation BEFORE UPDATE OR DELETE ON field_review_decisions
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER field_adjudications_no_mutation BEFORE UPDATE OR DELETE ON field_adjudications
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
