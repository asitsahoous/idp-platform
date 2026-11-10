-- Tenant-scoped document types created by human onboarding approval.
-- Platform taxonomy in document_types.py is unchanged; these rows are runtime-only.

CREATE TABLE tenant_document_types (
    tenant_id TEXT NOT NULL,
    type_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    sector_id TEXT NOT NULL,
    version TEXT NOT NULL DEFAULT 'v1',
    status TEXT NOT NULL CHECK (status IN ('recognized', 'draft_extract')),
    markers JSONB NOT NULL CHECK (jsonb_typeof(markers) = 'array'),
    schema_json JSONB NOT NULL CHECK (jsonb_typeof(schema_json) = 'object'),
    element_contract_json JSONB NOT NULL CHECK (jsonb_typeof(element_contract_json) = 'object'),
    retry_policy_json JSONB NOT NULL CHECK (jsonb_typeof(retry_policy_json) = 'object'),
    routing_profile_json JSONB NOT NULL CHECK (jsonb_typeof(routing_profile_json) = 'object'),
    cells_json JSONB NOT NULL CHECK (jsonb_typeof(cells_json) = 'object'),
    source_run_id UUID,
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    proposal_sha256 TEXT NOT NULL CHECK (proposal_sha256 ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (tenant_id, type_id)
);
CREATE INDEX tenant_document_types_status_idx
    ON tenant_document_types(tenant_id, status);
