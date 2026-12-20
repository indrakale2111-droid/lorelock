"""Unit tests for ActionMutationGate, prerequisites, atomicity, and deep clone isolation."""

from backend.app.graph.mystery_seed import build_midnight_study_mystery
from backend.app.models.verifier_models import (
    ProposedAction,
    StructuredClaim,
    VerificationRequest,
)
from backend.app.sessions.store import InMemorySessionStore
from backend.app.verifier import ActionMutationGate, ContradictionVerifier


def test_invalid_room_unlock_action_leaves_graph_unchanged() -> None:
    """Cannot unlock wine_cellar before fact_torn_prescription is discovered."""
    world = build_midnight_study_mystery()
    before = world.to_snapshot()

    verifier = ContradictionVerifier()
    gate = ActionMutationGate()

    request = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        proposed_actions=[
            ProposedAction(
                action_id="act_unlock",
                action_type="unlock_location",
                actor_npc_id="arthur_pendelton",
                target_location_id="wine_cellar",
            )
        ],
    )
    result = verifier.verify(world, request)
    assert result.is_valid is False
    assert result.overall_status == "invalid_action"
    assert result.violations[0].rule_code == "INVALID_WORLD_ACTION"

    report = gate.commit_verified_actions(world, result)
    assert report.committed is False
    assert report.applied_action_ids == []
    assert world.get_node("wine_cellar")["is_locked"] is True
    assert world.to_snapshot() == before


def test_valid_room_unlock_prerequisites() -> None:
    """Unlocking wine_cellar succeeds once fact_torn_prescription is discovered."""
    world = build_midnight_study_mystery()
    world.mark_fact_discovered_by_player("fact_torn_prescription")

    verifier = ContradictionVerifier()
    gate = ActionMutationGate()

    request = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        proposed_actions=[
            ProposedAction(
                action_id="act_unlock",
                action_type="unlock_location",
                actor_npc_id="arthur_pendelton",
                target_location_id="wine_cellar",
                fact_id="fact_torn_prescription",
            )
        ],
    )
    result = verifier.verify(world, request)
    assert result.is_valid is True

    report = gate.commit_verified_actions(world, result)
    assert report.committed is True
    assert report.applied_action_ids == ["act_unlock"]
    assert world.get_node("wine_cellar")["is_locked"] is False


def test_zero_graph_mutation_and_atomic_batch_rejection() -> None:
    """A mixed valid+invalid batch commits ZERO mutations to the real graph."""
    world = build_midnight_study_mystery()
    before = world.to_snapshot()

    verifier = ContradictionVerifier()
    gate = ActionMutationGate()

    request = VerificationRequest(
        npc_id="dr_victor_hale",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_ok",
                claim_type="alibi_location",
                subject_id="dr_victor_hale",
                location_id="conservatory",
                claimed_time="22:10",
            )
        ],
        proposed_actions=[
            ProposedAction(
                action_id="act_reveal_ok",
                action_type="reveal_clue",
                actor_npc_id="dr_victor_hale",
                fact_id="fact_torn_prescription",
            ),
            ProposedAction(
                action_id="act_unlock_bad",
                action_type="unlock_location",
                actor_npc_id="dr_victor_hale",
                target_location_id="wine_cellar",
            ),
        ],
    )
    # Full verification rejects the turn and prevents act_reveal_ok from running
    result = verifier.verify(world, request)
    assert result.is_valid is False
    report = gate.commit_verified_actions(world, result)
    assert report.committed is False
    assert world.to_snapshot() == before

    # Even if someone forged a VerificationResult bypassing verify(), gate dry-run still blocks atomically
    forged = result.model_copy(
        update={
            "is_valid": True,
            "approved_actions": request.proposed_actions,
        }
    )
    forged_report = gate.commit_verified_actions(world, forged)
    assert forged_report.committed is False
    assert world.to_snapshot() == before


def test_break_cover_story_grant_item_and_update_knowledge() -> None:
    """Tests remaining verified world actions when prerequisites are met."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()
    gate = ActionMutationGate()

    # Without clue discovered, breaking Dr. Hale's cover story fails
    req_fail = VerificationRequest(
        npc_id="dr_victor_hale",
        game_time="22:30",
        proposed_actions=[
            ProposedAction(
                action_id="act_break",
                action_type="break_cover_story",
                actor_npc_id="dr_victor_hale",
                lie_id="lie_hale_alibi_conservatory",
            )
        ],
    )
    assert verifier.verify(world, req_fail).is_valid is False

    # Discover clue -> break cover story, grant brass key to Arthur, teach Arthur the clue
    world.mark_fact_discovered_by_player("fact_torn_prescription")
    req_ok = VerificationRequest(
        npc_id="dr_victor_hale",
        game_time="22:30",
        proposed_actions=[
            ProposedAction(
                action_id="act_break",
                action_type="break_cover_story",
                actor_npc_id="dr_victor_hale",
                lie_id="lie_hale_alibi_conservatory",
                fact_id="fact_torn_prescription",
            ),
            ProposedAction(
                action_id="act_grant",
                action_type="grant_item",
                actor_npc_id="dr_victor_hale",
                item_id="item_brass_cellar_key",
                target_character_id="arthur_pendelton",
            ),
            ProposedAction(
                action_id="act_teach",
                action_type="update_npc_knowledge",
                actor_npc_id="dr_victor_hale",
                target_character_id="arthur_pendelton",
                fact_id="fact_torn_prescription",
            ),
        ],
    )
    res_ok = verifier.verify(world, req_ok)
    assert res_ok.is_valid is True
    report = gate.commit_verified_actions(world, res_ok)
    assert report.committed is True
    assert report.applied_action_ids == ["act_break", "act_grant", "act_teach"]

    remaining_lies = [
        lie.id for lie in world.get_active_authorized_lies("dr_victor_hale", about_time="22:10")
    ]
    assert "lie_hale_alibi_conservatory" not in remaining_lies
    assert "lie_hale_no_cellar_key" in remaining_lies
    assert world.get_item_owner("item_brass_cellar_key", "22:30") == "arthur_pendelton"
    assert world.knows("arthur_pendelton", "fact_torn_prescription", "22:30") is True


def test_deep_session_clone_isolation_nested_attributes() -> None:
    """Mutating nested lists inside Session A's graph does not leak into Session B."""
    store = InMemorySessionStore()
    s1 = store.create_session("iso-a")
    s2 = store.create_session("iso-b")
    clone = s1.graph.clone()

    # Mutate nested list attributes on a node and an edge in s1
    s1.graph.graph.nodes["fact_torn_prescription"]["related_entity_ids"].append("tampered")
    s1.graph.graph["dr_victor_hale"]["item_brass_cellar_key"][
        "lie_hale_no_cellar_key"
    ]["referenced_fact_ids"].append("tampered_fact")

    assert (
        "tampered"
        not in s2.graph.graph.nodes["fact_torn_prescription"]["related_entity_ids"]
    )
    assert (
        "tampered_fact"
        not in s2.graph.graph["dr_victor_hale"]["item_brass_cellar_key"][
            "lie_hale_no_cellar_key"
        ]["referenced_fact_ids"]
    )
    assert (
        "tampered"
        not in clone.graph.nodes["fact_torn_prescription"]["related_entity_ids"]
    )


def test_actor_spoofing_duplicate_grants_and_same_timestamp_regrant() -> None:
    """Blocks cross-NPC actor spoofing & dual grants while allowing clean same-timestamp handoffs."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()
    gate = ActionMutationGate()

    # 1. Speaking NPC cannot spoof another character's actor_npc_id
    spoof_res = verifier.verify(
        world,
        VerificationRequest(
            npc_id="arthur_pendelton",
            game_time="22:30",
            proposed_actions=[
                ProposedAction(
                    action_id="act_spoof",
                    action_type="reveal_clue",
                    actor_npc_id="dr_victor_hale",
                    fact_id="fact_secret_arsenic_vial",
                )
            ],
        ),
    )
    assert spoof_res.is_valid is False
    assert spoof_res.violations[0].rule_code == "INVALID_WORLD_ACTION"

    # 2. Cannot grant the same item twice in one batch (e.g., to player AND to Arthur)
    dual_grant = verifier.verify(
        world,
        VerificationRequest(
            npc_id="dr_victor_hale",
            game_time="22:30",
            proposed_actions=[
                ProposedAction(
                    action_id="g1",
                    action_type="grant_item",
                    actor_npc_id="dr_victor_hale",
                    item_id="item_brass_cellar_key",
                    target_character_id=None,
                ),
                ProposedAction(
                    action_id="g2",
                    action_type="grant_item",
                    actor_npc_id="dr_victor_hale",
                    item_id="item_brass_cellar_key",
                    target_character_id="arthur_pendelton",
                ),
            ],
        ),
    )
    assert dual_grant.is_valid is False
    assert dual_grant.violations[0].rule_code == "INVALID_WORLD_ACTION"

    # 3. Sequential handoff at the same game_time ("22:30") preserves valid intervals
    step1 = verifier.verify(
        world,
        VerificationRequest(
            npc_id="dr_victor_hale",
            game_time="22:30",
            proposed_actions=[
                ProposedAction(
                    action_id="g_step1",
                    action_type="grant_item",
                    actor_npc_id="dr_victor_hale",
                    item_id="item_brass_cellar_key",
                    target_character_id="arthur_pendelton",
                )
            ],
        ),
    )
    assert gate.commit_verified_actions(world, step1).committed is True

    step2 = verifier.verify(
        world,
        VerificationRequest(
            npc_id="arthur_pendelton",
            game_time="22:30",
            proposed_actions=[
                ProposedAction(
                    action_id="g_step2",
                    action_type="grant_item",
                    actor_npc_id="arthur_pendelton",
                    item_id="item_brass_cellar_key",
                    target_character_id="elena_vance",
                )
            ],
        ),
    )
    assert gate.commit_verified_actions(world, step2).committed is True
    assert world.get_item_owner("item_brass_cellar_key", "22:30") == "elena_vance"
    assert world.validate_consistency() == []
