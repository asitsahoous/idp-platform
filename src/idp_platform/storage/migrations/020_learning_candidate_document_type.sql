-- Extend governed learning candidates to DOCUMENT_TYPE onboarding proposals.

ALTER TABLE learning_candidate_snapshots
    DROP CONSTRAINT IF EXISTS learning_candidate_snapshots_candidate_kind_check;

ALTER TABLE learning_candidate_snapshots
    ADD CONSTRAINT learning_candidate_snapshots_candidate_kind_check
    CHECK (candidate_kind IN ('ELEMENT_SKILL', 'TYPE_ELEMENT_CELL', 'DOCUMENT_TYPE'));

ALTER TABLE learning_candidate_snapshots
    DROP CONSTRAINT IF EXISTS learning_candidate_snapshots_check;

ALTER TABLE learning_candidate_snapshots
    ADD CONSTRAINT learning_candidate_snapshots_scope_check
    CHECK (
        (candidate_kind = 'ELEMENT_SKILL' AND document_type_id IS NULL)
        OR (candidate_kind = 'TYPE_ELEMENT_CELL'
            AND document_type_id IS NOT NULL
            AND length(trim(document_type_id)) > 0)
        OR (candidate_kind = 'DOCUMENT_TYPE'
            AND document_type_id IS NOT NULL
            AND length(trim(document_type_id)) > 0)
    );
