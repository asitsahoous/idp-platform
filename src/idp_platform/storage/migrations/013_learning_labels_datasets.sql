CREATE TABLE learning_labels (
    label_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    adjudication_id UUID NOT NULL REFERENCES field_adjudications(adjudication_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    label_value JSONB NOT NULL,
    label_schema_version TEXT NOT NULL,
    lineage JSONB NOT NULL CHECK (jsonb_typeof(lineage)='object' AND lineage <> '{}'::jsonb),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key), UNIQUE (tenant_id, adjudication_id)
);
CREATE TABLE dataset_snapshots (
    dataset_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    dataset_name TEXT NOT NULL,
    label_ids JSONB NOT NULL CHECK (jsonb_typeof(label_ids)='array' AND jsonb_array_length(label_ids)>0),
    label_set_sha256 TEXT NOT NULL CHECK (label_set_sha256 ~ '^[0-9a-f]{64}$'),
    manifest JSONB NOT NULL CHECK (jsonb_typeof(manifest)='object' AND manifest <> '{}'::jsonb),
    status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status='DRAFT'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key), UNIQUE (tenant_id, dataset_name, label_set_sha256)
);
CREATE OR REPLACE FUNCTION reject_learning_registry_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION '% is append-only', TG_TABLE_NAME; END; $$;
CREATE TRIGGER learning_labels_no_mutation BEFORE UPDATE OR DELETE ON learning_labels
FOR EACH ROW EXECUTE FUNCTION reject_learning_registry_mutation();
CREATE TRIGGER dataset_snapshots_no_mutation BEFORE UPDATE OR DELETE ON dataset_snapshots
FOR EACH ROW EXECUTE FUNCTION reject_learning_registry_mutation();
