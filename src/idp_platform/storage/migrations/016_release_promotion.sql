-- M5.4 governed promotion plane. Every table is append-only. A release is an
-- immutable pin of its candidate, datasets and runtime configuration; evaluation,
-- approval and lifecycle changes are separate appended records. Nothing here
-- edits a live prompt, skill, cell, rule, route, or model.

CREATE TABLE releases (
    release_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    candidate_kind TEXT NOT NULL CHECK (candidate_kind IN ('PATTERN_PROPOSAL','LEARNING_CANDIDATE')),
    candidate_id UUID NOT NULL,
    candidate_sha256 TEXT NOT NULL CHECK (candidate_sha256 ~ '^[0-9a-f]{64}$'),
    candidate_consent_state TEXT NOT NULL,
    training_dataset_id UUID NOT NULL REFERENCES dataset_snapshots(dataset_id),
    heldout_dataset_id UUID NOT NULL REFERENCES dataset_snapshots(dataset_id),
    runtime_config JSONB NOT NULL CHECK (jsonb_typeof(runtime_config)='object' AND runtime_config <> '{}'::jsonb),
    runtime_config_sha256 TEXT NOT NULL CHECK (runtime_config_sha256 ~ '^[0-9a-f]{64}$'),
    model_backed BOOLEAN NOT NULL,
    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    CHECK (training_dataset_id <> heldout_dataset_id)
);

CREATE TABLE release_evaluations (
    evaluation_record_id UUID PRIMARY KEY,
    release_id UUID NOT NULL REFERENCES releases(release_id),
    tenant_id TEXT NOT NULL,
    evaluation_id UUID NOT NULL REFERENCES evaluation_runs(evaluation_id),
    evaluation_manifest_sha256 TEXT NOT NULL CHECK (evaluation_manifest_sha256 ~ '^[0-9a-f]{64}$'),
    heldout_label_set_sha256 TEXT NOT NULL CHECK (heldout_label_set_sha256 ~ '^[0-9a-f]{64}$'),
    calibration_digest TEXT CHECK (calibration_digest IS NULL OR calibration_digest ~ '^[0-9a-f]{64}$'),
    outcome TEXT NOT NULL CHECK (outcome IN ('PASS','FAIL','INCONCLUSIVE')),
    reasons JSONB NOT NULL CHECK (jsonb_typeof(reasons)='array'),
    recorded_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE release_approvals (
    approval_id UUID PRIMARY KEY,
    release_id UUID NOT NULL UNIQUE REFERENCES releases(release_id),
    tenant_id TEXT NOT NULL,
    snapshot_sha256 TEXT NOT NULL CHECK (snapshot_sha256 ~ '^[0-9a-f]{64}$'),
    approver_id TEXT NOT NULL,
    rationale TEXT NOT NULL CHECK (char_length(rationale) BETWEEN 1 AND 1000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE release_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id UUID NOT NULL REFERENCES releases(release_id),
    tenant_id TEXT NOT NULL,
    from_state TEXT,
    to_state TEXT NOT NULL CHECK (to_state IN
        ('DRAFT','EVALUATED','INCONCLUSIVE','APPROVED','SHADOW','CANARY','ACTIVE','ROLLED_BACK','DEMOTED')),
    actor TEXT NOT NULL,
    reason TEXT NOT NULL CHECK (char_length(reason) BETWEEN 1 AND 1000),
    detail JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX release_events_release_idx ON release_events(release_id, event_id);

CREATE TABLE learning_freezes (
    freeze_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('FREEZE','UNFREEZE')),
    actor TEXT NOT NULL,
    reason TEXT NOT NULL CHECK (char_length(reason) BETWEEN 1 AND 1000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX learning_freezes_tenant_idx ON learning_freezes(tenant_id, freeze_id);

CREATE TRIGGER releases_no_mutation BEFORE UPDATE OR DELETE ON releases
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER release_evaluations_no_mutation BEFORE UPDATE OR DELETE ON release_evaluations
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER release_approvals_no_mutation BEFORE UPDATE OR DELETE ON release_approvals
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER release_events_no_mutation BEFORE UPDATE OR DELETE ON release_events
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER learning_freezes_no_mutation BEFORE UPDATE OR DELETE ON learning_freezes
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
