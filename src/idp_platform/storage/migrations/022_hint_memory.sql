-- L1 subtractive hint memory. Catalogs are tenant-scoped and append-only.
-- A hint may only escalate a field to review; it never names a value.

CREATE TABLE hint_sets (
    hint_set_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    document_type_id TEXT NOT NULL,
    type_digest TEXT NOT NULL CHECK (type_digest ~ '^[0-9a-f]{64}$'),
    field_id TEXT NOT NULL,
    element_type TEXT NOT NULL,
    layout_signature TEXT NOT NULL CHECK (layout_signature ~ '^[0-9a-f]{64}$'),
    source_family TEXT NOT NULL,
    hint_kind TEXT NOT NULL CHECK (hint_kind = 'ESCALATE'),
    support_count INTEGER NOT NULL CHECK (support_count > 0),
    correction_rate NUMERIC NOT NULL CHECK (correction_rate >= 0 AND correction_rate <= 1),
    source_decision_ids JSONB NOT NULL CHECK (jsonb_typeof(source_decision_ids)='array' AND jsonb_array_length(source_decision_ids)>0),
    hint_sha256 TEXT NOT NULL CHECK (hint_sha256 ~ '^[0-9a-f]{64}$'),
    generated_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, hint_sha256)
);
CREATE INDEX hint_sets_lookup_idx
    ON hint_sets(tenant_id, document_type_id, type_digest, layout_signature, field_id);

CREATE TABLE hint_set_retirements (
    retirement_id UUID PRIMARY KEY,
    hint_set_id UUID NOT NULL REFERENCES hint_sets(hint_set_id),
    tenant_id TEXT NOT NULL,
    reason_code TEXT NOT NULL CHECK (reason_code IN (
        'TYPE_DIGEST_SKEW', 'FALSE_ESCALATION', 'REVIEW_QUEUE_SHARE', 'MANUAL'
    )),
    detail JSONB NOT NULL CHECK (jsonb_typeof(detail)='object'),
    retired_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE hint_set_bindings (
    binding_id UUID PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    tenant_id TEXT NOT NULL,
    catalog_sha256 TEXT NOT NULL CHECK (catalog_sha256 ~ '^[0-9a-f]{64}$'),
    catalog JSONB NOT NULL CHECK (jsonb_typeof(catalog)='array'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (run_id)
);

CREATE TRIGGER hint_sets_no_mutation BEFORE UPDATE OR DELETE ON hint_sets
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER hint_set_retirements_no_mutation BEFORE UPDATE OR DELETE ON hint_set_retirements
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER hint_set_bindings_no_mutation BEFORE UPDATE OR DELETE ON hint_set_bindings
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();

ALTER TABLE improvement_ledger_entries DROP CONSTRAINT IF EXISTS improvement_ledger_entries_entry_kind_check;
ALTER TABLE improvement_ledger_entries ADD CONSTRAINT improvement_ledger_entries_entry_kind_check
    CHECK (entry_kind IN (
        'LEARNING_CANDIDATE_DRAFTED',
        'PATTERN_PROPOSED',
        'RELEASE_CREATED',
        'RELEASE_APPROVED',
        'RELEASE_DEMOTED',
        'TRIPWIRE',
        'LEARNING_FREEZE',
        'HINT_SET_BOUND',
        'HINT_SET_RETIRED'
    ));
