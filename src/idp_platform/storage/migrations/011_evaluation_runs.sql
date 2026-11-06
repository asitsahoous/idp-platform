CREATE TABLE evaluation_runs (
    evaluation_id UUID PRIMARY KEY,
    suite_id TEXT NOT NULL,
    route TEXT NOT NULL CHECK (route IN ('fixture','ollama')),
    manifest JSONB NOT NULL CHECK (jsonb_typeof(manifest)='object'),
    manifest_sha256 TEXT NOT NULL CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$'),
    metrics JSONB NOT NULL CHECK (jsonb_typeof(metrics)='object'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (manifest_sha256)
);
CREATE TABLE evaluation_model_attempts (
    attempt_id UUID PRIMARY KEY,
    evaluation_id UUID NOT NULL REFERENCES evaluation_runs(evaluation_id),
    provider TEXT NOT NULL CHECK (provider IN ('fixture','ollama')),
    model_reference TEXT NOT NULL,
    route TEXT NOT NULL,
    latency_ms INTEGER CHECK (latency_ms >= 0),
    token_estimate INTEGER CHECK (token_estimate >= 0),
    cost_estimate NUMERIC(18,8) CHECK (cost_estimate >= 0),
    configuration_pin TEXT NOT NULL CHECK (configuration_pin ~ '^[0-9a-f]{64}$'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE FUNCTION reject_evaluation_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'evaluation records are append-only'; END; $$;
CREATE TRIGGER evaluation_runs_no_mutation BEFORE UPDATE OR DELETE ON evaluation_runs FOR EACH ROW EXECUTE FUNCTION reject_evaluation_mutation();
CREATE TRIGGER evaluation_model_attempts_no_mutation BEFORE UPDATE OR DELETE ON evaluation_model_attempts FOR EACH ROW EXECUTE FUNCTION reject_evaluation_mutation();
