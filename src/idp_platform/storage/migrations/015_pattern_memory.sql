-- M5.3 long-term pattern memory. Both tables are tenant-scoped and append-only.
-- Nothing here can reach a prompt, skill, cell, rule, route, or model: proposals
-- are inert DRAFT records for human review.

CREATE TABLE pattern_memory_snapshots (
    snapshot_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    document_type_id TEXT NOT NULL,
    element_type TEXT NOT NULL,
    layout_family TEXT NOT NULL,
    source_family TEXT NOT NULL,
    sample_count INTEGER NOT NULL CHECK (sample_count > 0),
    action_counts JSONB NOT NULL CHECK (jsonb_typeof(action_counts)='object'),
    reason_counts JSONB NOT NULL CHECK (jsonb_typeof(reason_counts)='object'),
    annotated_count INTEGER NOT NULL CHECK (annotated_count >= 0),
    adjudicated_count INTEGER NOT NULL CHECK (adjudicated_count >= 0),
    source_decision_ids JSONB NOT NULL CHECK (jsonb_typeof(source_decision_ids)='array' AND jsonb_array_length(source_decision_ids)>0),
    pattern_sha256 TEXT NOT NULL CHECK (pattern_sha256 ~ '^[0-9a-f]{64}$'),
    generated_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, pattern_sha256)
);
CREATE INDEX pattern_memory_cell_idx
    ON pattern_memory_snapshots(tenant_id, document_type_id, element_type, layout_family, created_at);

CREATE TABLE pattern_proposals (
    proposal_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    snapshot_id UUID NOT NULL REFERENCES pattern_memory_snapshots(snapshot_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status = 'DRAFT'),
    proposal JSONB NOT NULL CHECK (jsonb_typeof(proposal)='object' AND proposal <> '{}'::jsonb),
    proposal_sha256 TEXT NOT NULL CHECK (proposal_sha256 ~ '^[0-9a-f]{64}$'),
    consent_state TEXT NOT NULL,
    proposed_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, snapshot_id)
);

CREATE TRIGGER pattern_memory_snapshots_no_mutation BEFORE UPDATE OR DELETE ON pattern_memory_snapshots
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER pattern_proposals_no_mutation BEFORE UPDATE OR DELETE ON pattern_proposals
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
