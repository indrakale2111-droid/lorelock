"""Session management interface and in-memory implementation for LoreLock.

Each player/judge receives an independent ``GameSession`` containing its own
isolated ``TemporalWorldGraph`` instance so concurrent players can never
accidentally mutate each other's mystery state.

Cloud Run Persistence Note:
    ``InMemorySessionStore`` is ideal for the single-container hackathon MVP
    deployed with ``--max-instances=1``. However, RAM is wiped on container
    restarts or scale-to-zero, and multiple Cloud Run instances do not share
    process memory. Because all callers depend only on the ``SessionStore``
    interface, a future ``FirestoreSessionStore`` can be dropped in later by
    serializing ``session.graph.to_snapshot()`` to JSON—without rewriting the
    graph, verifier, or API routes.
"""

from __future__ import annotations

import threading
import uuid
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.app.graph.mystery_seed import build_midnight_study_mystery
from backend.app.graph.world_graph import TemporalWorldGraph


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class GameSession:
    """Isolated runtime state for one detective game session."""

    session_id: str
    graph: TemporalWorldGraph
    created_at: datetime = field(default_factory=_utc_now)
    last_accessed_at: datetime = field(default_factory=_utc_now)
    turn_count: int = 0
    conversation_history: list[dict[str, Any]] = field(default_factory=list)
    telemetry_log: list[dict[str, Any]] = field(default_factory=list)
    lock: threading.RLock = field(
        default_factory=threading.RLock,
        repr=False,
        compare=False,
    )


class SessionStore(ABC):
    """Repository interface for managing independent LoreLock game sessions."""

    @abstractmethod
    def create_session(self, session_id: str | None = None) -> GameSession:
        """Create and store a brand-new session with a fresh mystery graph."""

    @abstractmethod
    def get_session(self, session_id: str) -> GameSession | None:
        """Return an existing session by ID, or None if missing/expired."""

    @abstractmethod
    def save_session(self, session: GameSession) -> None:
        """Persist updated session state back into the store."""

    @abstractmethod
    def delete_session(self, session_id: str) -> bool:
        """Delete a session by ID; return True if it existed."""

    @abstractmethod
    def reset_session(self, session_id: str) -> GameSession:
        """Reset an existing session back to a fresh initial mystery graph."""

    @abstractmethod
    def list_session_ids(self) -> list[str]:
        """Return active session IDs currently stored."""


class InMemorySessionStore(SessionStore):
    """Thread-safe in-memory SessionStore with TTL expiration and LRU cap."""

    def __init__(
        self,
        graph_factory: Callable[[], TemporalWorldGraph] = build_midnight_study_mystery,
        ttl_minutes: int = 30,
        max_sessions: int = 100,
    ) -> None:
        if ttl_minutes <= 0:
            raise ValueError("ttl_minutes must be positive.")
        if max_sessions <= 0:
            raise ValueError("max_sessions must be positive.")

        self._graph_factory = graph_factory
        self._ttl = timedelta(minutes=ttl_minutes)
        self._max_sessions = max_sessions
        self._sessions: dict[str, GameSession] = {}
        self._lock = threading.RLock()

    def _prune_expired(self, now: datetime) -> None:
        expired_ids = [
            sid
            for sid, session in self._sessions.items()
            if now - session.last_accessed_at > self._ttl
        ]
        for sid in expired_ids:
            del self._sessions[sid]

    def _evict_oldest_if_full(self) -> None:
        while len(self._sessions) >= self._max_sessions:
            oldest_sid = min(
                self._sessions,
                key=lambda sid: self._sessions[sid].last_accessed_at,
            )
            del self._sessions[oldest_sid]

    def create_session(self, session_id: str | None = None) -> GameSession:
        with self._lock:
            now = _utc_now()
            self._prune_expired(now)
            sid = session_id or str(uuid.uuid4())
            if sid not in self._sessions:
                self._evict_oldest_if_full()
            session = GameSession(
                session_id=sid,
                graph=self._graph_factory(),
                created_at=now,
                last_accessed_at=now,
            )
            self._sessions[sid] = session
            return session

    def get_session(self, session_id: str) -> GameSession | None:
        with self._lock:
            now = _utc_now()
            self._prune_expired(now)
            session = self._sessions.get(session_id)
            if session is None:
                return None
            session.last_accessed_at = now
            return session

    def save_session(self, session: GameSession) -> None:
        with self._lock:
            now = _utc_now()
            self._prune_expired(now)
            if session.session_id not in self._sessions:
                self._evict_oldest_if_full()
            session.last_accessed_at = now
            self._sessions[session.session_id] = session

    def delete_session(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None

    def reset_session(self, session_id: str) -> GameSession:
        with self._lock:
            now = _utc_now()
            self._prune_expired(now)
            session = self._sessions.get(session_id)
            if session is None:
                raise KeyError(f"Session '{session_id}' does not exist.")
            with session.lock:
                session.graph = self._graph_factory()
                session.turn_count = 0
                session.conversation_history = []
                session.telemetry_log = []
                session.last_accessed_at = now
            return session

    def list_session_ids(self) -> list[str]:
        with self._lock:
            self._prune_expired(_utc_now())
            return sorted(self._sessions.keys())
