ALTER TABLE package_runs DROP CONSTRAINT IF EXISTS package_runs_status_check;
ALTER TABLE package_runs ADD CONSTRAINT package_runs_status_check CHECK (status IN (
    'PENDING','RUNNING','PARKED','WAITING_REVIEW','COMPLETED','FAILED','BLOCKED_VERSION_SKEW'
));

CREATE TABLE IF NOT EXISTS review_cases (
    review_case_id UUID PRIMARY KEY,
    run_id UUID NOT NULL UNIQUE REFERENCES package_runs(run_id),
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('OPEN','DECIDED','APPLIED')),
    exception_index JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS review_decisions (
    decision_id UUID PRIMARY KEY,
    review_case_id UUID NOT NULL REFERENCES review_cases(review_case_id),
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    tenant_id TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    decision JSONB NOT NULL,
    reviewer_id TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (review_case_id, decision_id)
);

CREATE OR REPLACE FUNCTION reject_review_decision_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'review_decisions is append-only';
END;
$$;

DROP TRIGGER IF EXISTS review_decisions_no_update ON review_decisions;
CREATE TRIGGER review_decisions_no_update
    BEFORE UPDATE OR DELETE ON review_decisions
    FOR EACH ROW EXECUTE FUNCTION reject_review_decision_mutation();
