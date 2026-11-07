-- Append-only daily improvement ledger (governance visibility; never mutates runtime).

CREATE TABLE improvement_ledger_entries (
    entry_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    entry_kind TEXT NOT NULL CHECK (entry_kind IN (
        'LEARNING_CANDIDATE_DRAFTED',
        'PATTERN_PROPOSED',
        'RELEASE_CREATED',
        'RELEASE_APPROVED',
        'RELEASE_DEMOTED',
        'TRIPWIRE',
        'LEARNING_FREEZE'
    )),
    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    summary JSONB NOT NULL CHECK (jsonb_typeof(summary) = 'object' AND summary <> '{}'::jsonb),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX improvement_ledger_tenant_idx
    ON improvement_ledger_entries(tenant_id, created_at DESC);

CREATE OR REPLACE FUNCTION reject_improvement_ledger_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'improvement_ledger_entries is append-only';
END;
$$;

CREATE TRIGGER improvement_ledger_entries_no_mutation
    BEFORE UPDATE OR DELETE ON improvement_ledger_entries
    FOR EACH ROW EXECUTE FUNCTION reject_improvement_ledger_mutation();
