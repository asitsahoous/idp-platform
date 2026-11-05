ALTER TABLE outbox_events ADD COLUMN IF NOT EXISTS claimed_by TEXT;
ALTER TABLE outbox_events ADD COLUMN IF NOT EXISTS claim_token UUID;

CREATE INDEX IF NOT EXISTS outbox_expired_claim_idx
    ON outbox_events (claimed_until)
    WHERE published_at IS NULL;
