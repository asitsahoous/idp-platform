CREATE TABLE IF NOT EXISTS packet_runs (
    packet_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    sector_id TEXT NOT NULL,
    packet_type_id TEXT NOT NULL,
    packet_version TEXT NOT NULL,
    manifest_digest TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'OPEN','INCOMPLETE','READY_FOR_VERIFICATION','REVIEW_REQUIRED','COMPLETED'
    )),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS packet_runs_tenant_created_idx
    ON packet_runs (tenant_id, created_at DESC);

CREATE TABLE IF NOT EXISTS packet_documents (
    packet_document_id UUID PRIMARY KEY,
    packet_id UUID NOT NULL REFERENCES packet_runs(packet_id),
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    document_type_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'RECEIVED','CLASSIFICATION_EXCEPTION','SEGMENTATION_EXCEPTION','PROCESSING','COMPLETED','FAILED'
    )),
    provenance JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (packet_id, run_id)
);

CREATE INDEX IF NOT EXISTS packet_documents_packet_type_idx
    ON packet_documents (packet_id, document_type_id, created_at);

CREATE TABLE IF NOT EXISTS packet_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    packet_id UUID NOT NULL REFERENCES packet_runs(packet_id),
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS packet_events_packet_idx ON packet_events (packet_id, event_id);

CREATE OR REPLACE FUNCTION reject_packet_event_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'packet_events is append-only';
END;
$$;

DROP TRIGGER IF EXISTS packet_events_no_update ON packet_events;
CREATE TRIGGER packet_events_no_update
    BEFORE UPDATE OR DELETE ON packet_events
    FOR EACH ROW EXECUTE FUNCTION reject_packet_event_mutation();
