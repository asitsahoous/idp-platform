CREATE TABLE IF NOT EXISTS learning_evidence_events (
    evidence_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    event_schema_version TEXT NOT NULL DEFAULT '1',
    event_kind TEXT NOT NULL CHECK (event_kind IN ('CORRECTION','ADJUDICATION','BLIND_AUDIT')),
    document_id TEXT NOT NULL,
    field_id TEXT,
    element_type TEXT,
    layout_family TEXT,
    source_family TEXT,
    original_value JSONB,
    corrected_value JSONB,
    value_kind TEXT NOT NULL CHECK (value_kind IN ('SOURCE_TRUTH','BUSINESS_NORMALIZED','REVIEWER_DISPOSITION')),
    reason_code TEXT NOT NULL CHECK (reason_code IN (
        'GEOMETRY','OCR','RECOGNITION','SEMANTIC_INTERPRETATION','NORMALIZATION',
        'MISSING_VALUE','UNSUPPORTED_VALUE','SOURCE_DOCUMENT_ERROR','REVIEWER_PREFERENCE'
    )),
    exception_trigger TEXT NOT NULL,
    source_page INTEGER CHECK (source_page IS NULL OR source_page > 0),
    evidence_regions JSONB NOT NULL DEFAULT '[]'::jsonb,
    crop_artifact JSONB,
    reviewer_id TEXT NOT NULL,
    reviewed_at TIMESTAMPTZ NOT NULL,
    adjudication_status TEXT NOT NULL CHECK (adjudication_status IN (
        'PENDING','GOLD','REVIEWED','WEAK','EXCLUDED','CONFLICTED'
    )),
    consent_state TEXT NOT NULL CHECK (consent_state IN (
        'EVALUATION_AND_CALIBRATION_ONLY','TENANT_TRAINING_ALLOWED',
        'PLATFORM_ELEMENT_TRAINING_ALLOWED','REVOKED'
    )),
    permission_scope JSONB NOT NULL,
    provenance JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS learning_evidence_run_idx
    ON learning_evidence_events (run_id, created_at);

CREATE INDEX IF NOT EXISTS learning_evidence_candidate_input_idx
    ON learning_evidence_events (tenant_id, event_kind, adjudication_status, created_at);

CREATE OR REPLACE FUNCTION reject_learning_evidence_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'learning_evidence_events is append-only';
END;
$$;

DROP TRIGGER IF EXISTS learning_evidence_events_no_update ON learning_evidence_events;
CREATE TRIGGER learning_evidence_events_no_update
    BEFORE UPDATE OR DELETE ON learning_evidence_events
    FOR EACH ROW EXECUTE FUNCTION reject_learning_evidence_mutation();
