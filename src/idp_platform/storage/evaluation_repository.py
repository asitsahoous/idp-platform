"""Append-only persistence for reproducible evaluation evidence."""
from __future__ import annotations
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

class EvaluationRepository:
    def __init__(self, pool: ConnectionPool): self.pool = pool

    def record(self, manifest: dict, metrics: dict, attempts: list[dict]) -> tuple[UUID, bool]:
        digest = manifest["manifest_sha256"]
        with self.pool.connection() as connection, connection.transaction():
            row = connection.execute("SELECT evaluation_id FROM evaluation_runs WHERE manifest_sha256=%s", (digest,)).fetchone()
            if row: return row["evaluation_id"], False
            evaluation_id = uuid4()
            connection.execute("INSERT INTO evaluation_runs(evaluation_id,suite_id,route,manifest,manifest_sha256,metrics) VALUES (%s,%s,%s,%s,%s,%s)", (evaluation_id, manifest["suite_id"], manifest["route"], Jsonb(manifest), digest, Jsonb(metrics)))
            for attempt in attempts:
                connection.execute("INSERT INTO evaluation_model_attempts(attempt_id,evaluation_id,provider,model_reference,route,latency_ms,token_estimate,cost_estimate,configuration_pin) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", (uuid4(), evaluation_id, attempt["provider"], attempt["model_reference"], attempt["route"], attempt.get("latency_ms"), attempt.get("token_estimate"), attempt.get("cost_estimate"), attempt["configuration_pin"]))
            return evaluation_id, True
