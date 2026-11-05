"""Lease-fenced LangGraph PostgreSQL checkpoint storage."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer


class LeaseLost(RuntimeError):
    """Raised when an execution may no longer write its durable state."""


def _checkpoint_serde() -> JsonPlusSerializer:
    """Explicitly allow only the platform's durable state enums.

    LangGraph is moving its MessagePack serde to a strict allow-list.  The
    graph deliberately stores these ``StrEnum`` values, so leaving the default
    permissive behavior would make existing threads unreadable after that
    upstream switch.
    """
    return JsonPlusSerializer(
        allowed_msgpack_modules=[
            ("idp_platform.contracts.base", "AcceptanceState"),
            ("idp_platform.contracts.base", "ExecutionStatus"),
            ("idp_platform.contracts.base", "GovernanceStatus"),
        ]
    )


class FencedPostgresSaver(PostgresSaver):
    """A run-bound saver that fences every LangGraph checkpoint transaction.

    Both upstream write methods call `_cursor(pipeline=True)`. This override
    validates the lease in the same transaction as checkpoint SQL, preventing
    a stale worker from publishing a checkpoint after takeover. It depends on
    the inspected PostgresSaver 3.2.0 cursor contract.
    """

    def __init__(self, conn: Connection, run_id: UUID, token: UUID, generation: int) -> None:
        super().__init__(conn, serde=_checkpoint_serde())
        self._run_id = run_id
        self._token = token
        self._generation = generation

    @contextmanager
    def _cursor(self, *, pipeline: bool = False):  # type: ignore[override]
        if not pipeline:
            with super()._cursor(pipeline=False) as cursor:
                yield cursor
            return
        with self.lock, self.conn.transaction(), self.conn.cursor(
            binary=True, row_factory=dict_row
        ) as cursor:
            lease = cursor.execute(
                "SELECT 1 FROM execution_leases WHERE run_id=%s AND fencing_token=%s "
                "AND generation=%s AND expires_at > clock_timestamp() FOR UPDATE",
                (self._run_id, self._token, self._generation),
            ).fetchone()
            if lease is None:
                raise LeaseLost("Execution lease is no longer current for checkpoint write")
            yield cursor

    def _verify_thread(self, config: dict) -> None:
        thread_id = config.get("configurable", {}).get("thread_id")
        if thread_id != str(self._run_id):
            raise LeaseLost("Checkpoint thread does not match the fenced execution")

    def put(self, config, checkpoint, metadata, new_versions):  # type: ignore[override]
        self._verify_thread(config)
        return super().put(config, checkpoint, metadata, new_versions)

    def put_writes(self, config, writes, task_id, task_path=""):  # type: ignore[override]
        self._verify_thread(config)
        return super().put_writes(config, writes, task_id, task_path)


@contextmanager
def open_checkpointer(
    database_url: str,
    *,
    run_id: UUID | None = None,
    token: UUID | None = None,
    generation: int | None = None,
) -> Iterator[PostgresSaver]:
    """Open a plain saver for setup or a saver fenced to one execution lease."""
    with Connection.connect(
        database_url, autocommit=True, prepare_threshold=0, row_factory=dict_row
    ) as bootstrap_connection:
        PostgresSaver(bootstrap_connection, serde=_checkpoint_serde()).setup()
    if run_id is None and token is None and generation is None:
        with Connection.connect(
            database_url, autocommit=True, prepare_threshold=0, row_factory=dict_row
        ) as connection:
            yield PostgresSaver(connection, serde=_checkpoint_serde())
        return
    if run_id is None or token is None or generation is None:
        raise ValueError("Fenced checkpointers require run_id, token, and generation")
    with Connection.connect(
        database_url, autocommit=True, prepare_threshold=0, row_factory=dict_row
    ) as connection:
        yield FencedPostgresSaver(connection, run_id, token, generation)
