-- Durable tenant overlays so onboarding markers and GOLD cell patterns survive restart.

CREATE TABLE tenant_learning_overlays (
    tenant_id TEXT PRIMARY KEY,
    markers JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(markers) = 'object'),
    field_patterns JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(field_patterns) = 'object'),
    cell_patterns JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(cell_patterns) = 'object'),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
