from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import get_settings  # noqa: E402
from backend.core.sessions import SessionStore, get_store  # noqa: E402


@pytest.fixture(autouse=True)
def clean_sessions():
    """Sessions are process-global; isolate every test."""
    store = get_store()
    for session_id in list(store._sessions):
        store.clear(session_id)
    yield
    for session_id in list(store._sessions):
        store.clear(session_id)


@pytest.fixture
def settings():
    return get_settings()


@pytest.fixture
def fresh_store() -> SessionStore:
    return SessionStore()


@pytest.fixture
def index_ready() -> None:
    from backend.core.vectorstore import count

    if count() == 0:
        pytest.skip("vector store is empty; run `make ingest` first")
