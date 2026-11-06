-- M5.6 retention policy records. Append-only; the effective policy per record class
-- is the latest row. Policies are advisory records and reports: nothing deletes
-- evidence, and a legal hold makes the class ineligible for any future purge.

CREATE TABLE retention_policies (
    policy_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    record_class TEXT NOT NULL CHECK (record_class IN ('ARTIFACTS','AUDIT','EVIDENCE','ROUTING','RUN_EVENTS')),
    retention_days INTEGER NOT NULL CHECK (retention_days BETWEEN 1 AND 3650),
    legal_hold BOOLEAN NOT NULL DEFAULT false,
    set_by TEXT NOT NULL,
    reason TEXT NOT NULL CHECK (char_length(reason) BETWEEN 1 AND 1000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX retention_policies_tenant_idx ON retention_policies(tenant_id, record_class, policy_id);

CREATE TRIGGER retention_policies_no_mutation BEFORE UPDATE OR DELETE ON retention_policies
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
