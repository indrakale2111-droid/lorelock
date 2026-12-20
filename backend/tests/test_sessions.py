"""Unit tests for SessionStore and InMemorySessionStore isolation."""

import time

import pytest

from backend.app.sessions.store import InMemorySessionStore


def test_create_and_retrieve_independent_sessions() -> None:
    """Mutating one session's graph or history must never affect another session."""
    store = InMemorySessionStore()
    s1 = store.create_session("player-a")
    s2 = store.create_session("player-b")

    assert store.get_session("player-a") is s1
    assert store.get_session("player-b") is s2
    assert s1.graph is not s2.graph

    # Mutate player-a only
    s1.graph.unlock_location("wine_cellar")
    s1.graph.record_npc_knowledge(
        "arthur_pendelton", "fact_torn_prescription", "22:30", "disclosed_by_player"
    )
    s1.turn_count = 3
    s1.conversation_history.append({"role": "player", "content": "Show me the cellar!"})
    store.save_session(s1)

    # Verify player-a changed while player-b stayed completely untouched
    s1_loaded = store.get_session("player-a")
    s2_loaded = store.get_session("player-b")
    assert s1_loaded is not None and s2_loaded is not None

    assert s1_loaded.graph.get_node("wine_cellar")["is_locked"] is False
    assert s1_loaded.graph.knows("arthur_pendelton", "fact_torn_prescription", "22:30") is True
    assert s1_loaded.turn_count == 3

    assert s2_loaded.graph.get_node("wine_cellar")["is_locked"] is True
    assert s2_loaded.graph.knows("arthur_pendelton", "fact_torn_prescription", "22:30") is False
    assert s2_loaded.turn_count == 0
    assert s2_loaded.conversation_history == []


def test_reset_session_restores_clean_graph() -> None:
    """reset_session rebuilds a fresh mystery graph and clears turn history."""
    store = InMemorySessionStore()
    session = store.create_session("judge-1")
    session.graph.unlock_location("wine_cellar")
    session.turn_count = 4
    session.conversation_history.append({"role": "player", "content": "Test"})
    session.telemetry_log.append({"rule": "none"})

    reset = store.reset_session("judge-1")
    assert reset.session_id == "judge-1"
    assert reset.graph.get_node("wine_cellar")["is_locked"] is True
    assert reset.turn_count == 0
    assert reset.conversation_history == []
    assert reset.telemetry_log == []


def test_delete_session_and_missing_session_behavior() -> None:
    """Deleting a session removes it; missing lookups return None or raise KeyError."""
    store = InMemorySessionStore()
    store.create_session("temp-session")

    assert store.delete_session("temp-session") is True
    assert store.delete_session("temp-session") is False
    assert store.get_session("temp-session") is None

    with pytest.raises(KeyError, match="does not exist"):
        store.reset_session("temp-session")


def test_in_memory_session_cap_eviction() -> None:
    """Creating sessions beyond max_sessions evicts the least-recently-used session."""
    store = InMemorySessionStore(max_sessions=2, ttl_minutes=30)
    store.create_session("s1")
    time.sleep(0.01)
    store.create_session("s2")
    time.sleep(0.01)
    # Touch s1 so s2 becomes the oldest accessed
    assert store.get_session("s1") is not None
    time.sleep(0.01)
    store.create_session("s3")

    assert store.list_session_ids() == ["s1", "s3"]
    assert store.get_session("s2") is None
