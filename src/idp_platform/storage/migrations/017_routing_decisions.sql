-- M5.5 shadow/canary routing decisions. Append-only and deterministic: the same
-- release, subject key and mode always resolves to the same stored decision.
-- Shadow decisions never carry authority; canary authority is bounded by percent.

CREATE TABLE routing_decisions (
    decision_id UUID PRIMARY KEY,
    release_id UUID NOT NULL REFERENCES releases(release_id),
    tenant_id TEXT NOT NULL,
    subject_key TEXT NOT NULL CHECK (char_length(subject_key) BETWEEN 1 AND 200),
    mode TEXT NOT NULL CHECK (mode IN ('SHADOW','CANARY')),
    bucket INTEGER NOT NULL CHECK (bucket BETWEEN 0 AND 99),
    canary_percent INTEGER NOT NULL CHECK (canary_percent BETWEEN 0 AND 25),
    served BOOLEAN NOT NULL,
    authority TEXT NOT NULL CHECK (authority IN ('NONE','BOUNDED')),
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (release_id, subject_key, mode),
    CHECK (mode <> 'SHADOW' OR (served = false AND authority = 'NONE')),
    CHECK (served = false OR authority = 'BOUNDED')
);

CREATE TABLE tripwire_events (
    tripwire_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id UUID NOT NULL REFERENCES releases(release_id),
    tenant_id TEXT NOT NULL,
    reason_code TEXT NOT NULL CHECK (reason_code IN
        ('CUSTODY_FAILURE','PROVENANCE_FAILURE','INVALID_PIN','CRITICAL_ESCAPE',
         'IMMUTABLE_RULE_VIOLATION','SAFETY_REGRESSION','OPERATIONAL_DEGRADATION')),
    actor TEXT NOT NULL,
    detail JSONB NOT NULL DEFAULT '{}'::jsonb,
    demoted BOOLEAN NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TRIGGER routing_decisions_no_mutation BEFORE UPDATE OR DELETE ON routing_decisions
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
CREATE TRIGGER tripwire_events_no_mutation BEFORE UPDATE OR DELETE ON tripwire_events
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
