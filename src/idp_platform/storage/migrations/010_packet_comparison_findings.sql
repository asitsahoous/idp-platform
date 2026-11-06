CREATE TABLE packet_comparison_results (
    result_id UUID PRIMARY KEY,
    packet_id UUID NOT NULL REFERENCES packet_runs(packet_id),
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    disposition TEXT NOT NULL CHECK (disposition IN ('PASS','REVIEW_CANDIDATE','INPUT_INCOMPLETE')),
    reason_code TEXT,
    evidence JSONB NOT NULL CHECK (jsonb_typeof(evidence)='array'),
    detail JSONB NOT NULL CHECK (jsonb_typeof(detail)='object'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (packet_id, rule_id, rule_version, request_digest)
);
CREATE INDEX packet_comparison_results_packet_idx
    ON packet_comparison_results(packet_id, created_at, rule_id);

CREATE TABLE packet_findings (
    finding_id UUID PRIMARY KEY,
    packet_id UUID NOT NULL REFERENCES packet_runs(packet_id),
    result_id UUID NOT NULL UNIQUE REFERENCES packet_comparison_results(result_id),
    rule_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    evidence JSONB NOT NULL CHECK (jsonb_typeof(evidence)='array' AND jsonb_array_length(evidence)>0),
    status TEXT NOT NULL CHECK (status='OPEN'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX packet_findings_packet_idx ON packet_findings(packet_id, created_at, rule_id);

CREATE FUNCTION reject_packet_comparison_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'packet comparison records are append-only';
END;
$$;
CREATE TRIGGER packet_comparison_results_no_mutation BEFORE UPDATE OR DELETE ON packet_comparison_results
FOR EACH ROW EXECUTE FUNCTION reject_packet_comparison_mutation();
CREATE TRIGGER packet_findings_no_mutation BEFORE UPDATE OR DELETE ON packet_findings
FOR EACH ROW EXECUTE FUNCTION reject_packet_comparison_mutation();
