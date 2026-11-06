-- M5.2 human-in-the-loop: richer outcomes, confirmed reason codes, and bounded
-- evidence annotations. Existing rows are untouched; all tables stay append-only.

ALTER TABLE field_review_decisions DROP CONSTRAINT IF EXISTS field_review_decisions_action_check;
ALTER TABLE field_review_decisions ADD CONSTRAINT field_review_decisions_action_check
    CHECK (action IN ('ACCEPT','CORRECT','ABSTAIN','ESCALATE','MISSING','AMBIGUOUS','UNSUPPORTED'));

-- The reviewer-confirmed taxonomy value lives in reason_code. The suggestion the
-- interface offered and the free-text note are stored for audit only; neither is
-- ever treated as trusted taxonomy.
ALTER TABLE field_review_decisions
    ADD COLUMN reason_suggestion TEXT,
    ADD COLUMN reviewer_note TEXT CHECK (reviewer_note IS NULL OR char_length(reviewer_note) <= 1000);

-- Each annotation is a NEW evidence region. The original extraction, its
-- evidence regions, and the source artifact are never modified; the annotation
-- is linked to the source artifact hash, page, coordinates, reviewer, and time.
CREATE TABLE field_evidence_annotations (
    annotation_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    occurrence_id UUID NOT NULL REFERENCES field_occurrences(occurrence_id),
    field_decision_id UUID NOT NULL UNIQUE REFERENCES field_review_decisions(field_decision_id),
    source_artifact_id TEXT NOT NULL,
    source_sha256 TEXT NOT NULL CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
    page INTEGER NOT NULL CHECK (page >= 1),
    coordinate_space TEXT NOT NULL CHECK (coordinate_space = 'image_pixels'),
    page_width INTEGER NOT NULL CHECK (page_width > 0),
    page_height INTEGER NOT NULL CHECK (page_height > 0),
    bbox JSONB NOT NULL CHECK (jsonb_typeof(bbox)='array' AND jsonb_array_length(bbox)=4),
    kind TEXT NOT NULL CHECK (kind IN ('ADD','ADJUST')),
    adjusts_region_index INTEGER CHECK (adjusts_region_index IS NULL OR adjusts_region_index >= 0),
    reviewer_id TEXT NOT NULL,
    annotated_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((kind = 'ADJUST') = (adjusts_region_index IS NOT NULL))
);
CREATE INDEX field_evidence_annotations_occurrence_idx
    ON field_evidence_annotations(tenant_id, occurrence_id, created_at);
CREATE TRIGGER field_evidence_annotations_no_mutation BEFORE UPDATE OR DELETE ON field_evidence_annotations
    FOR EACH ROW EXECUTE FUNCTION reject_field_review_mutation();
