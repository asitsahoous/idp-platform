"""Factory for durable LangGraph PostgreSQL checkpoint storage."""

from contextlib import contextmanager
from typing import Iterator

from langgraph.checkpoint.postgres import PostgresSaver


@contextmanager
def open_checkpointer(database_url: str) -> Iterator[PostgresSaver]:
    """Open and initialize LangGraph's separate checkpoint tables."""
    with PostgresSaver.from_conn_string(database_url) as saver:
        saver.setup()
        yield saver
