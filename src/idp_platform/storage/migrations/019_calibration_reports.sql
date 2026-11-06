-- Phase B: server-computed calibration reports. Append-only evidence; a report can
-- only support a model-backed release evaluation, it never changes a route.

CREATE TABLE calibration_reports (
    report_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    report_sha256 TEXT NOT NULL CHECK (report_sha256 ~ '^[0-9a-f]{64}$'),
    model_reference TEXT NOT NULL CHECK (char_length(model_reference) BETWEEN 1 AND 200),
    status TEXT NOT NULL CHECK (status IN ('VALID','INSUFFICIENT_SAMPLES','MISCALIBRATED')),
    report JSONB NOT NULL CHECK (jsonb_typeof(report)='object'),
    recorded_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, report_sha256)
);

CREATE TRIGGER calibration_reports_no_mutation BEFORE UPDATE OR DELETE ON calibration_reports
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
