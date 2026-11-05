CREATE TABLE IF NOT EXISTS execution_attempts (
    attempt_id UUID PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES package_runs(run_id),
    operation_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('RESERVED','COMPLETED')),
    owner_token UUID NOT NULL,
    owner_generation BIGINT NOT NULL,
    result JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    UNIQUE (run_id, operation_key),
    CHECK ((status = 'RESERVED' AND result IS NULL AND completed_at IS NULL) OR
           (status = 'COMPLETED' AND result IS NOT NULL AND completed_at IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS execution_attempts_run_idx ON execution_attempts (run_id, created_at);
