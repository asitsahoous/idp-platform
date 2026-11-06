CREATE TABLE learning_candidate_snapshots (
    candidate_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    evidence_id UUID NOT NULL REFERENCES learning_evidence_events(evidence_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    candidate_kind TEXT NOT NULL CHECK (candidate_kind IN ('ELEMENT_SKILL','TYPE_ELEMENT_CELL')),
    element_kind TEXT NOT NULL,
    document_type_id TEXT,
    proposal JSONB NOT NULL CHECK (jsonb_typeof(proposal)='object' AND proposal <> '{}'::jsonb),
    proposal_sha256 TEXT NOT NULL CHECK (proposal_sha256 ~ '^[0-9a-f]{64}$'),
    provenance JSONB NOT NULL CHECK (jsonb_typeof(provenance)='object' AND provenance <> '{}'::jsonb),
    status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status='DRAFT'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    CHECK ((candidate_kind='ELEMENT_SKILL' AND document_type_id IS NULL)
        OR (candidate_kind='TYPE_ELEMENT_CELL' AND document_type_id IS NOT NULL
            AND length(trim(document_type_id)) > 0))
);

CREATE INDEX learning_candidate_evidence_idx
    ON learning_candidate_snapshots(tenant_id,evidence_id,created_at);

CREATE OR REPLACE FUNCTION reject_learning_candidate_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'learning_candidate_snapshots is append-only';
END;
$$;
CREATE TRIGGER learning_candidate_snapshots_no_mutation
    BEFORE UPDATE OR DELETE ON learning_candidate_snapshots
    FOR EACH ROW EXECUTE FUNCTION reject_learning_candidate_mutation();
