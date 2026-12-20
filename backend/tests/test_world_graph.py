"""Comprehensive unit tests for LoreLock's three-layer TemporalWorldGraph."""

import pytest

from backend.app.graph.mystery_seed import build_midnight_study_mystery
from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.models.graph_models import (
    AuthorizedLieRecord,
    BeliefRecord,
    CharacterNode,
    EventNode,
    FactNode,
    ItemNode,
    LocationNode,
    StatedClaimRecord,
)


def test_create_characters_and_locations() -> None:
    """Characters and locations are stored with typed Layer 1 metadata."""
    world = TemporalWorldGraph(current_game_time="22:00")
    world.add_character(
        CharacterNode(id="detective", name="Inspector Rao", role="Investigator")
    )
    world.add_location(
        LocationNode(id="hallway", name="Main Hallway", is_locked=False)
    )

    assert world.has_node("detective")
    assert world.has_node("hallway")
    assert world.get_node("detective")["layer"] == "world_truth"
    assert world.get_node("detective")["node_type"] == "character"
    assert world.get_node("hallway")["node_type"] == "location"
    assert world.get_node("hallway")["is_locked"] is False


def test_add_temporal_facts_and_events() -> None:
    """Temporal facts and events link participants and locations properly."""
    world = TemporalWorldGraph(current_game_time="22:30")
    world.add_character(CharacterNode(id="alice", name="Alice", role="Guest"))
    world.add_location(LocationNode(id="parlor", name="Parlor"))
    world.add_fact(
        FactNode(
            id="fact_glass_broken",
            summary="A window pane cracked at 22:05.",
            occurred_at="22:05",
            is_secret=True,
            related_entity_ids=["parlor"],
        )
    )
    world.record_event(
        EventNode(
            id="evt_window_break",
            summary="Window breaks in the Parlor.",
            timestamp="22:05",
            location_id="parlor",
            participant_ids=["alice"],
            is_secret=True,
        )
    )

    assert world.get_node("fact_glass_broken")["occurred_at"] == "22:05"
    assert world.has_node("evt_window_break")
    assert world.graph.has_edge("evt_window_break", "parlor", key="occurred_at:parlor")
    assert world.graph.has_edge(
        "alice", "evt_window_break", key="participated_in:evt_window_break"
    )


def test_get_character_location_and_half_open_intervals() -> None:
    """Back-to-back [t_start, t_end) intervals resolve cleanly; overlaps fail."""
    world = TemporalWorldGraph()
    world.add_character(CharacterNode(id="elena", name="Elena", role="Niece"))
    world.add_location(LocationNode(id="conservatory", name="Conservatory"))
    world.add_location(LocationNode(id="study", name="Study"))

    world.record_character_location("elena", "conservatory", "21:30", "22:00")
    world.record_character_location("elena", "study", "22:00", "22:05")

    assert world.get_character_location("elena", "21:59") == "conservatory"
    assert world.get_character_location("elena", "22:00") == "study"
    assert world.get_character_location("elena", "22:04") == "study"
    assert world.get_character_location("elena", "22:05") is None

    with pytest.raises(ValueError, match="Overlapping location interval"):
        world.record_character_location("elena", "conservatory", "22:02", "22:10")


def test_get_item_owner_and_overlap_rejection() -> None:
    """Item ownership tracks intervals and blocks overlapping dual ownership."""
    world = TemporalWorldGraph()
    world.add_character(CharacterNode(id="hale", name="Dr. Hale", role="Doctor"))
    world.add_character(CharacterNode(id="arthur", name="Arthur", role="Butler"))
    world.add_item(ItemNode(id="key", name="Brass Key", is_clue=True))

    world.record_item_ownership("hale", "key", "21:45", "22:10")
    world.record_item_ownership("arthur", "key", "22:10", "22:30")

    assert world.get_item_owner("key", "21:44") is None
    assert world.get_item_owner("key", "21:45") == "hale"
    assert world.get_item_owner("key", "22:09") == "hale"
    assert world.get_item_owner("key", "22:10") == "arthur"

    with pytest.raises(ValueError, match="Overlapping ownership"):
        world.record_item_ownership("arthur", "key", "22:00", "22:15")


def test_character_vital_status_at_time() -> None:
    """Dead characters appear alive before death_time and dead at/after death_time."""
    world = build_midnight_study_mystery()

    assert world.get_character_status_at("lord_vance", "22:14") == "alive"
    assert world.get_character_status_at("lord_vance", "22:15") == "dead"
    assert world.get_character_status_at("lord_vance", "22:30") == "dead"
    assert world.get_character_status_at("arthur_pendelton", "22:30") == "alive"


def test_record_npc_knowledge_and_knows_timestamps() -> None:
    """knows(npc, fact, t) is False before since_t and True at/after since_t."""
    world = build_midnight_study_mystery()

    # Arthur discovered the body at 22:20; Elena heard at 22:22.
    assert world.knows("arthur_pendelton", "fact_lord_vance_dead", "22:19") is False
    assert world.knows("arthur_pendelton", "fact_lord_vance_dead", "22:20") is True
    assert world.knows("arthur_pendelton", "fact_lord_vance_dead", "22:30") is True

    assert world.knows("elena_vance", "fact_lord_vance_dead", "22:21") is False
    assert world.knows("elena_vance", "fact_lord_vance_dead", "22:22") is True

    # Unknown fact returns False safely.
    assert world.knows("arthur_pendelton", "nonexistent_fact", "22:30") is False


def test_npc_visibility_filters_out_unwitnessed_secrets() -> None:
    """Secret facts never appear inside visible worlds of NPCs who don't know them."""
    world = build_midnight_study_mystery()

    arthur_view = world.get_npc_visible_world("arthur_pendelton", "22:30")
    arthur_fact_ids = {kf.fact.id for kf in arthur_view.known_facts}
    assert arthur_fact_ids == {
        "fact_wine_cellar_locked",
        "fact_lord_vance_dead",
        "fact_brandy_bitter_smell",
    }
    assert arthur_view.hidden_secret_count == 4
    assert "fact_secret_arsenic_vial" not in arthur_fact_ids
    assert "fact_torn_prescription" not in arthur_fact_ids
    assert "fact_hale_stole_cellar_key" not in arthur_fact_ids
    assert "fact_elena_argument" not in arthur_fact_ids

    hale_view = world.get_npc_visible_world("dr_victor_hale", "22:30")
    hale_fact_ids = {kf.fact.id for kf in hale_view.known_facts}
    assert "fact_secret_arsenic_vial" in hale_fact_ids
    assert "fact_torn_prescription" in hale_fact_ids
    assert "fact_hale_stole_cellar_key" in hale_fact_ids
    # Elena's secret argument MUST still be excluded from Dr. Hale's view!
    assert "fact_elena_argument" not in hale_fact_ids
    assert hale_view.hidden_secret_count == 1


def test_npc_beliefs_and_prior_statements() -> None:
    """Layer 3 stores sincere mistaken beliefs and cross-turn prior statements."""
    world = build_midnight_study_mystery()

    elena_beliefs = world.get_npc_beliefs("elena_vance", "22:30")
    assert len(elena_beliefs) == 1
    assert elena_beliefs[0].id == "belief_elena_saw_arthur"
    assert elena_beliefs[0].is_accurate is False

    # Not yet formed before 22:10
    assert world.get_npc_beliefs("elena_vance", "22:05") == []

    world.record_npc_statement(
        StatedClaimRecord(
            id="stmt_arthur_t1",
            npc_id="arthur_pendelton",
            turn_number=1,
            game_time="22:30",
            claim_type="alibi_location",
            subject_id="arthur_pendelton",
            target_id="kitchen",
            claimed_time="22:00",
            statement="I was polishing the silver tea tray in the Kitchen at 22:00.",
        )
    )
    stmts = world.get_npc_statements("arthur_pendelton")
    assert len(stmts) == 1
    assert stmts[0].target_id == "kitchen"


def test_authorized_deception_and_deactivation() -> None:
    """Authorized cover stories are returned while active and hidden when broken."""
    world = build_midnight_study_mystery()

    active_at_2210 = world.get_active_authorized_lies("dr_victor_hale", about_time="22:10")
    assert any(lie.id == "lie_hale_alibi_conservatory" for lie in active_at_2210)
    # Ground truth still knows Dr. Hale was actually in the Study at 22:10!
    assert world.get_character_location("dr_victor_hale", "22:10") == "study"

    assert world.deactivate_authorized_lie("dr_victor_hale", "lie_hale_alibi_conservatory") is True
    after_break = world.get_active_authorized_lies("dr_victor_hale", about_time="22:10")
    assert all(lie.id != "lie_hale_alibi_conservatory" for lie in after_break)


def test_authorized_deception_safety_invariants() -> None:
    """Authorized lies cannot invent entities, leak unknown secrets, or resurrect the dead."""
    world = build_midnight_study_mystery()

    # 1. Nonexistent target room
    with pytest.raises(ValueError, match="does not exist"):
        world.register_authorized_lie(
            AuthorizedLieRecord(
                id="lie_bad_room",
                npc_id="arthur_pendelton",
                claim_type="alibi_location",
                subject_id="arthur_pendelton",
                claimed_target_id="secret_attic",
                statement="I was in the secret attic.",
                t_start="22:00",
                t_end="22:10",
            )
        )

    # 2. Referencing an unwitnessed secret fact
    with pytest.raises(ValueError, match="secret-disclosure safety"):
        world.register_authorized_lie(
            AuthorizedLieRecord(
                id="lie_bad_secret",
                npc_id="arthur_pendelton",
                claim_type="event_denial",
                subject_id="arthur_pendelton",
                claimed_target_id="kitchen",
                statement="I know nothing about the arsenic vial.",
                t_start="22:20",
                t_end="22:30",
                referenced_fact_ids=["fact_secret_arsenic_vial"],
            )
        )

    # 3. Dead victim appearing at another location after death_time
    with pytest.raises(ValueError, match="vitality safety"):
        world.register_authorized_lie(
            AuthorizedLieRecord(
                id="lie_bad_vital",
                npc_id="dr_victor_hale",
                claim_type="alibi_location",
                subject_id="lord_vance",
                claimed_target_id="conservatory",
                statement="Lord Vance walked into the Conservatory at 22:20.",
                t_start="22:16",
                t_end="22:25",
            )
        )


def test_midnight_study_mystery_seed_consistency() -> None:
    """Seed graph passes all structural, temporal, and safety consistency checks."""
    world = build_midnight_study_mystery()
    assert world.validate_consistency() == []

    # 3 suspects + 1 victim
    suspects = [
        nid
        for nid, data in world.graph.nodes(data=True)
        if data.get("node_type") == "character" and data.get("is_suspect")
    ]
    assert set(suspects) == {"arthur_pendelton", "elena_vance", "dr_victor_hale"}

    # Locked Wine Cellar prerequisite
    cellar = world.get_node("wine_cellar")
    assert cellar["is_locked"] is True
    assert cellar["unlock_clue_id"] == "fact_torn_prescription"

    # Key timeline spot checks
    assert world.get_character_location("elena_vance", "22:02") == "study"
    assert world.get_character_location("dr_victor_hale", "22:00") == "wine_cellar"
    assert world.get_character_location("dr_victor_hale", "22:10") == "study"
    assert world.get_character_location("arthur_pendelton", "22:10") == "kitchen"
    assert world.get_character_location("arthur_pendelton", "22:22") == "study"
    assert world.get_item_owner("item_brass_cellar_key", "22:00") == "dr_victor_hale"

    # Snapshot export includes all three layers and preserves valid node endpoints on KNOWS edges
    snapshot = world.to_snapshot()
    assert snapshot.summary["layer_world_truth_edges"] > 0
    assert snapshot.summary["layer_npc_knowledge_edges"] > 0
    assert snapshot.summary["layer_npc_belief_deception_edges"] > 0

    node_ids = {n["id"] for n in snapshot.nodes}
    knows_edges = [e for e in snapshot.edges if e.get("edge_type") == "KNOWS"]
    assert len(knows_edges) == snapshot.summary["layer_npc_knowledge_edges"]
    for ke in knows_edges:
        assert ke["source"] in node_ids
        assert ke["target"] in node_ids
        assert ke.get("knowledge_source") in {
            "witnessed",
            "disclosed_by_npc",
            "disclosed_by_player",
            "deduced",
            "background",
        }
