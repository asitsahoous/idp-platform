-- A logical document can be registered before its classification or extraction
-- exists. Keep original artifact/page identity independent of a derived run.
ALTER TABLE packet_documents ALTER COLUMN run_id DROP NOT NULL;
ALTER TABLE packet_documents ALTER COLUMN document_type_id DROP NOT NULL;
ALTER TABLE packet_documents ADD COLUMN source_artifact JSONB;
UPDATE packet_documents d SET source_artifact=p.source_artifact
FROM package_runs p WHERE p.run_id=d.run_id;
ALTER TABLE packet_documents ALTER COLUMN source_artifact SET NOT NULL;
ALTER TABLE packet_documents ADD COLUMN original_pages INTEGER[] NOT NULL DEFAULT '{}';
ALTER TABLE packet_documents ADD COLUMN idempotency_key TEXT;
ALTER TABLE packet_documents ADD COLUMN request_digest TEXT;
ALTER TABLE packet_documents ADD CONSTRAINT packet_document_registration_unique
    UNIQUE (packet_id,idempotency_key);

CREATE TABLE document_stage_records (
    stage_record_id UUID PRIMARY KEY,
    sequence BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,
    packet_document_id UUID NOT NULL REFERENCES packet_documents(packet_document_id),
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    stage TEXT NOT NULL CHECK (stage IN ('CLASSIFICATION','SEGMENTATION')),
    disposition TEXT NOT NULL CHECK (disposition IN ('KNOWN','UNKNOWN','AMBIGUOUS','FAILED','INCOMPLETE')),
    source_artifact JSONB NOT NULL,
    original_pages INTEGER[] NOT NULL,
    document_type_id TEXT,
    candidate_document_types TEXT[] NOT NULL DEFAULT '{}',
    resolved_pages INTEGER[] NOT NULL DEFAULT '{}',
    reason_code TEXT,
    provenance JSONB NOT NULL CHECK (jsonb_typeof(provenance)='object' AND provenance <> '{}'::jsonb),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (packet_document_id,idempotency_key),
    CHECK (disposition='KNOWN' OR (reason_code IS NOT NULL AND length(trim(reason_code)) > 0)),
    CHECK (
        (stage='CLASSIFICATION' AND cardinality(resolved_pages)=0
          AND ((disposition='KNOWN' AND document_type_id IS NOT NULL AND length(trim(document_type_id)) > 0 AND cardinality(candidate_document_types)=0)
            OR (disposition<>'KNOWN' AND document_type_id IS NULL)))
        OR
        (stage='SEGMENTATION' AND document_type_id IS NULL AND cardinality(candidate_document_types)=0
          AND ((disposition<>'KNOWN' AND cardinality(resolved_pages)=0)
            OR (disposition='KNOWN' AND cardinality(resolved_pages)>0 AND resolved_pages=original_pages)))
    ),
    CHECK (stage<>'CLASSIFICATION' OR disposition<>'AMBIGUOUS' OR cardinality(candidate_document_types)>=2)
);
CREATE INDEX document_stage_latest_idx
    ON document_stage_records(packet_document_id,stage,sequence DESC);

CREATE FUNCTION reject_document_stage_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'document_stage_records is append-only';
END;
$$;
CREATE TRIGGER document_stage_records_no_mutation BEFORE UPDATE OR DELETE ON document_stage_records
FOR EACH ROW EXECUTE FUNCTION reject_document_stage_mutation();

CREATE FUNCTION preserve_packet_document_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='DELETE' THEN
        RAISE EXCEPTION 'packet document identity is immutable';
    END IF;
    IF ROW(NEW.packet_document_id,NEW.packet_id,NEW.source_artifact,NEW.original_pages,NEW.provenance,NEW.idempotency_key,NEW.request_digest,NEW.created_at)
        IS DISTINCT FROM
       ROW(OLD.packet_document_id,OLD.packet_id,OLD.source_artifact,OLD.original_pages,OLD.provenance,OLD.idempotency_key,OLD.request_digest,OLD.created_at)
       OR (OLD.run_id IS NOT NULL AND NEW.run_id IS DISTINCT FROM OLD.run_id)
       OR (OLD.document_type_id IS NOT NULL AND NEW.document_type_id IS DISTINCT FROM OLD.document_type_id) THEN
        RAISE EXCEPTION 'packet document identity is immutable';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER packet_document_identity_no_mutation BEFORE UPDATE OR DELETE ON packet_documents
FOR EACH ROW EXECUTE FUNCTION preserve_packet_document_identity();

-- A stage's source/page snapshot must come from the registered logical document.
CREATE FUNCTION validate_document_stage_source() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE document packet_documents;
BEGIN
    SELECT * INTO STRICT document FROM packet_documents WHERE packet_document_id=NEW.packet_document_id;
    IF NEW.source_artifact IS DISTINCT FROM document.source_artifact
       OR NEW.original_pages IS DISTINCT FROM document.original_pages THEN
        RAISE EXCEPTION 'stage source/page snapshot does not match its document';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER document_stage_source_matches BEFORE INSERT ON document_stage_records
FOR EACH ROW EXECUTE FUNCTION validate_document_stage_source();

-- Legacy readiness was computed before classification/segmentation evidence
-- existed. Invalidate it during the upgrade, without waiting for an API read.
-- Preserve the old history and append the reason for each status transition in
-- the same migration transaction.
WITH affected AS (
    SELECT packet_id,status FROM packet_runs p
    WHERE status IN ('READY_FOR_VERIFICATION','REVIEW_REQUIRED','COMPLETED')
      AND EXISTS (SELECT 1 FROM packet_documents d WHERE d.packet_id=p.packet_id)
    FOR UPDATE
), invalidated AS (
    UPDATE packet_runs p SET status='INCOMPLETE',updated_at=now()
    FROM affected a WHERE p.packet_id=a.packet_id
    RETURNING p.packet_id,a.status AS previous_status
)
INSERT INTO packet_events(packet_id,event_type,payload)
SELECT packet_id,'PACKET_READINESS_INVALIDATED',jsonb_build_object(
    'previous_status',previous_status,
    'status','INCOMPLETE',
    'reason_code','MISSING_DOCUMENT_STAGE_EVIDENCE',
    'migration_version','008_document_stage_records.sql'
) FROM invalidated;
