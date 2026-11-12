"""In-memory conversation sessions with a TTL and a hard turn limit.

Deliberately not persisted: this is a privacy project, so conversations live
only in process memory and disappear on TTL expiry, on explicit clear, or on
restart.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from backend.config import get_settings

MAX_MESSAGE_CHARS = 4000


@dataclass
class Turn:
    role: str
    content: str


@dataclass
class Session:
    id: str
    created_at: float
    updated_at: float
    turns: list[Turn] = field(default_factory=list)
    summary: str | None = None

    def history_text(self) -> str:
        parts = []
        if self.summary:
            parts.append(f"Earlier conversation summary: {self.summary}")
        for turn in self.turns:
            speaker = "User" if turn.role == "user" else "Assistant"
            parts.append(f"{speaker}: {turn.content}")
        return "\n\n".join(parts) if parts else "None"


class SessionStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, Session] = {}

    def _ttl_seconds(self) -> float:
        return get_settings().session_ttl_minutes * 60.0

    def _max_turns(self) -> int:
        return get_settings().session_max_turns

    def get(self, session_id: str | None) -> Session:
        now = time.time()
        with self._lock:
            self._evict_locked(now)
            if session_id and session_id in self._sessions:
                session = self._sessions[session_id]
                session.updated_at = now
                return session
            new_session = Session(
                id=uuid.uuid4().hex,
                created_at=now,
                updated_at=now,
            )
            self._sessions[new_session.id] = new_session
            self._enforce_capacity_locked()
            return new_session

    def append(self, session: Session, user_message: str, assistant_message: str) -> None:
        now = time.time()
        with self._lock:
            session.turns.append(Turn("user", user_message))
            session.turns.append(Turn("assistant", assistant_message))
            session.updated_at = now

            limit = self._max_turns()
            if len(session.turns) > limit * 2:
                keep = session.turns[-limit * 2 :]
                dropped = session.turns[: -limit * 2]
                digest = " | ".join(f"{t.role}: {t.content[:120]}" for t in dropped[-6:])
                session.summary = ((session.summary + " ") if session.summary else "") + digest
                session.summary = session.summary[-1200:]
                session.turns = keep

    def clear(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None

    def stats(self) -> dict[str, Any]:
        with self._lock:
            self._evict_locked(time.time())
            return {"active_sessions": len(self._sessions)}

    def _evict_locked(self, now: float) -> None:
        ttl = self._ttl_seconds()
        expired = [sid for sid, s in self._sessions.items() if now - s.updated_at > ttl]
        for sid in expired:
            del self._sessions[sid]

    def _enforce_capacity_locked(self) -> None:
        limit = get_settings().session_max_count
        if len(self._sessions) <= limit:
            return
        oldest = sorted(self._sessions.values(), key=lambda s: s.updated_at)
        for session in oldest[: len(self._sessions) - limit]:
            self._sessions.pop(session.id, None)


_store = SessionStore()


def get_store() -> SessionStore:
    return _store
