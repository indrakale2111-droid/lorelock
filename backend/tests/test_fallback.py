"""Unit tests for deterministic safe fallback responses."""

from backend.app.graph.mystery_seed import build_midnight_study_mystery
from backend.app.models.verifier_models import (
    ProposedAction,
    StructuredClaim,
    VerificationRequest,
)
from backend.app.verifier import ContradictionVerifier


def test_safe_fallback_is_deterministic_and_leaks_no_secrets() -> None:
    """Failed verification returns reproducible, graph-safe fallback text and mutates nothing."""
    world = build_midnight_study_mystery()
    before = world.to_snapshot()
    verifier = ContradictionVerifier()

    cases = [
        (
            VerificationRequest(
                npc_id="arthur_pendelton",
                game_time="22:30",
                claims=[
                    StructuredClaim(
                        claim_id="c1",
                        claim_type="secret_fact_reference",
                        fact_id="fact_secret_arsenic_vial",
                    )
                ],
            ),
            "I have no knowledge of that, Detective.",
        ),
        (
            VerificationRequest(
                npc_id="arthur_pendelton",
                game_time="22:30",
                claims=[
                    StructuredClaim(
                        claim_id="c2",
                        claim_type="alibi_location",
                        subject_id="arthur_pendelton",
                        location_id="study",
                        claimed_time="22:00",
                    )
                ],
            ),
            "I cannot reliably recall that particular moment, Detective.",
        ),
        (
            VerificationRequest(
                npc_id="arthur_pendelton",
                game_time="22:30",
                claims=[
                    StructuredClaim(
                        claim_id="c3",
                        claim_type="vital_status",
                        subject_id="lord_vance",
                        claimed_status="alive",
                        claimed_time="22:20",
                    )
                ],
            ),
            "I cannot speak of the dead as though they were still with us, Detective.",
        ),
        (
            VerificationRequest(
                npc_id="arthur_pendelton",
                game_time="22:30",
                claims=[
                    StructuredClaim(
                        claim_id="c4",
                        claim_type="entity_reference",
                        item_id="golden_skeleton_key",
                    )
                ],
            ),
            "I have never heard of any such person, place, or object, Detective.",
        ),
        (
            VerificationRequest(
                npc_id="arthur_pendelton",
                game_time="22:30",
                claims=[
                    StructuredClaim(
                        claim_id="c5",
                        claim_type="inventory_ownership",
                        owner_id="arthur_pendelton",
                        item_id="item_brass_cellar_key",
                        claimed_owns=True,
                        claimed_time="22:30",
                    )
                ],
            ),
            "I cannot say with certainty who holds that item, Detective.",
        ),
        (
            VerificationRequest(
                npc_id="arthur_pendelton",
                game_time="22:30",
                proposed_actions=[
                    ProposedAction(
                        action_id="a1",
                        action_type="unlock_location",
                        actor_npc_id="arthur_pendelton",
                        target_location_id="wine_cellar",
                    )
                ],
            ),
            "I am unable to do that right now, Detective.",
        ),
    ]

    for request, expected_fallback in cases:
        res_a = verifier.verify(world, request)
        res_b = verifier.verify(world, request)
        assert res_a.is_valid is False
        assert res_a.fallback_response == expected_fallback
        assert res_b.fallback_response == expected_fallback
        assert "arsenic" not in res_a.fallback_response.lower()
        assert "prescription" not in res_a.fallback_response.lower()
        assert "fact_" not in res_a.fallback_response.lower()

    assert world.to_snapshot() == before
