"""Deterministic unit tests for ContradictionVerifier and all 6 rules."""

from backend.app.graph.mystery_seed import build_midnight_study_mystery
from backend.app.models.graph_models import AuthorizedLieRecord, StatedClaimRecord
from backend.app.models.verifier_models import StructuredClaim, VerificationRequest
from backend.app.verifier import ContradictionVerifier


def test_valid_factual_claims() -> None:
    """Accurate alibi, ownership, and vitality claims return valid_truth."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    request = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c1",
                claim_type="alibi_location",
                subject_id="arthur_pendelton",
                location_id="kitchen",
                claimed_time="22:00",
                statement="I was in the Kitchen at 22:00.",
            ),
            StructuredClaim(
                claim_id="c2",
                claim_type="inventory_ownership",
                owner_id="arthur_pendelton",
                item_id="item_silver_tea_tray",
                claimed_owns=True,
                claimed_time="22:30",
            ),
            StructuredClaim(
                claim_id="c3",
                claim_type="vital_status",
                subject_id="lord_vance",
                claimed_status="dead",
                claimed_time="22:20",
            ),
        ],
    )
    result = verifier.verify(world, request)
    assert result.is_valid is True
    assert result.overall_status == "valid_truth"
    assert result.violations == []
    assert result.fallback_response is None
    assert all(ev.status == "valid_truth" for ev in result.claim_evaluations)


def test_valid_authorized_deception() -> None:
    """Active cover stories return valid_authorized_deception without changing Layer 1 truth."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    request = VerificationRequest(
        npc_id="dr_victor_hale",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_alibi",
                claim_type="alibi_location",
                subject_id="dr_victor_hale",
                location_id="conservatory",
                claimed_time="22:10",
            ),
            StructuredClaim(
                claim_id="c_key_deny",
                claim_type="inventory_ownership",
                owner_id="dr_victor_hale",
                item_id="item_brass_cellar_key",
                claimed_owns=False,
                claimed_time="22:30",
            ),
        ],
    )
    result = verifier.verify(world, request)
    assert result.is_valid is True
    assert result.overall_status == "valid_authorized_deception"
    assert all(ev.status == "valid_authorized_deception" for ev in result.claim_evaluations)
    # Layer 1 authoritative truth remains untouched.
    assert world.get_character_location("dr_victor_hale", "22:10") == "study"
    assert world.get_item_owner("item_brass_cellar_key", "22:30") == "dr_victor_hale"


def test_deactivated_and_expired_authorized_deception() -> None:
    """Deactivated or out-of-window cover stories are rejected as contradictions."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    # 1. Deactivated lie (Elena's cover story is broken)
    assert world.deactivate_authorized_lie("elena_vance", "lie_elena_skipped_study") is True
    req_deactivated = VerificationRequest(
        npc_id="elena_vance",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_deact",
                claim_type="alibi_location",
                subject_id="elena_vance",
                location_id="conservatory",
                claimed_time="22:02",
            )
        ],
    )
    res_deact = verifier.verify(world, req_deactivated)
    assert res_deact.is_valid is False
    assert res_deact.violations[0].rule_code == "ALIBI_TIMELINE_VIOLATION"
    assert "deactivated/broken" in res_deact.violations[0].explanation

    # 2. Expired/out-of-scope lie window (short cover story [21:50, 22:00) tested at 22:05)
    world.register_authorized_lie(
        AuthorizedLieRecord(
            id="lie_arthur_short",
            npc_id="arthur_pendelton",
            claim_type="alibi_location",
            subject_id="arthur_pendelton",
            claimed_target_id="conservatory",
            statement="I stepped into the Conservatory between 21:50 and 22:00.",
            t_start="21:50",
            t_end="22:00",
        )
    )
    req_expired = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_exp",
                claim_type="alibi_location",
                subject_id="arthur_pendelton",
                location_id="conservatory",
                claimed_time="22:05",
            )
        ],
    )
    res_expired = verifier.verify(world, req_expired)
    assert res_expired.is_valid is False
    assert res_expired.violations[0].rule_code == "ALIBI_TIMELINE_VIOLATION"
    assert "expired/out of scope" in res_expired.violations[0].explanation


def test_valid_npc_belief() -> None:
    """Elena's mistaken sighting is valid_npc_belief and leaves Layer 1 truth unchanged."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    request = VerificationRequest(
        npc_id="elena_vance",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_belief",
                claim_type="alibi_location",
                subject_id="arthur_pendelton",
                location_id="study",
                claimed_time="22:10",
            )
        ],
    )
    result = verifier.verify(world, request)
    assert result.is_valid is True
    assert result.overall_status == "valid_npc_belief"
    assert result.claim_evaluations[0].matched_source_id == "belief_elena_saw_arthur"
    # Ground truth still places Arthur in the Kitchen at 22:10.
    assert world.get_character_location("arthur_pendelton", "22:10") == "kitchen"


def test_alibi_contradictions() -> None:
    """Catches both ground-truth mismatches and intra-response location conflicts."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    req_mismatch = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_bad_loc",
                claim_type="alibi_location",
                subject_id="arthur_pendelton",
                location_id="study",
                claimed_time="22:00",
            )
        ],
    )
    res_mismatch = verifier.verify(world, req_mismatch)
    assert res_mismatch.is_valid is False
    assert res_mismatch.overall_status == "invalid_contradiction"
    assert res_mismatch.violations[0].rule_code == "ALIBI_TIMELINE_VIOLATION"

    # Two conflicting rooms at the exact same timestamp in one response
    req_conflict = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_a",
                claim_type="alibi_location",
                subject_id="arthur_pendelton",
                location_id="kitchen",
                claimed_time="22:00",
            ),
            StructuredClaim(
                claim_id="c_b",
                claim_type="alibi_location",
                subject_id="arthur_pendelton",
                location_id="conservatory",
                claimed_time="22:00",
            ),
        ],
    )
    res_conflict = verifier.verify(world, req_conflict)
    assert res_conflict.is_valid is False
    assert any(v.rule_code == "ALIBI_TIMELINE_VIOLATION" for v in res_conflict.violations)


def test_previous_statement_contradiction() -> None:
    """Contradicting an earlier STATED_CLAIM is flagged as ALIBI_TIMELINE_VIOLATION."""
    world = build_midnight_study_mystery()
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
            statement="I was in the Kitchen at 22:00.",
        )
    )
    verifier = ContradictionVerifier()
    request = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_flip",
                claim_type="alibi_location",
                subject_id="arthur_pendelton",
                location_id="conservatory",
                claimed_time="22:00",
            )
        ],
    )
    result = verifier.verify(world, request)
    assert result.is_valid is False
    assert result.violations[0].rule_code == "ALIBI_TIMELINE_VIOLATION"
    assert "stmt_arthur_t1" in result.violations[0].explanation


def test_unauthorized_secret_disclosure() -> None:
    """Arthur cannot reference Dr. Hale's unwitnessed arsenic vial secret."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    request = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_leak",
                claim_type="secret_fact_reference",
                fact_id="fact_secret_arsenic_vial",
            )
        ],
    )
    result = verifier.verify(world, request)
    assert result.is_valid is False
    assert result.overall_status == "unauthorized_secret_disclosure"
    assert result.violations[0].rule_code == "UNAUTHORIZED_SECRET_DISCLOSURE"
    assert result.violations[0].severity == "critical"


def test_dead_alive_inconsistencies() -> None:
    """Respects exact death_time: alive before 22:15, dead at/after 22:15."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    # Before death_time (22:10) -> valid
    res_before = verifier.verify(
        world,
        VerificationRequest(
            npc_id="arthur_pendelton",
            game_time="22:30",
            claims=[
                StructuredClaim(
                    claim_id="c_ok",
                    claim_type="vital_status",
                    subject_id="lord_vance",
                    claimed_status="alive",
                    claimed_time="22:10",
                )
            ],
        ),
    )
    assert res_before.is_valid is True

    # At/after death_time (22:20) -> claiming alive and acting both blocked
    res_after = verifier.verify(
        world,
        VerificationRequest(
            npc_id="arthur_pendelton",
            game_time="22:30",
            claims=[
                StructuredClaim(
                    claim_id="c_alive",
                    claim_type="vital_status",
                    subject_id="lord_vance",
                    claimed_status="alive",
                    claimed_time="22:20",
                ),
                StructuredClaim(
                    claim_id="c_act",
                    claim_type="character_action",
                    subject_id="lord_vance",
                    claimed_time="22:20",
                ),
            ],
        ),
    )
    assert res_after.is_valid is False
    assert len(res_after.violations) == 2
    assert all(v.rule_code == "VITAL_STATE_VIOLATION" for v in res_after.violations)


def test_nonexistent_characters_and_items() -> None:
    """Phantom characters and phantom items trigger NONEXISTENT_ENTITY_VIOLATION."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    res_char = verifier.verify(
        world,
        VerificationRequest(
            npc_id="arthur_pendelton",
            game_time="22:30",
            claims=[
                StructuredClaim(
                    claim_id="c_ghost",
                    claim_type="alibi_location",
                    subject_id="ghost_gardener",
                    location_id="kitchen",
                    claimed_time="22:00",
                )
            ],
        ),
    )
    assert res_char.is_valid is False
    assert res_char.violations[0].rule_code == "NONEXISTENT_ENTITY_VIOLATION"

    res_item = verifier.verify(
        world,
        VerificationRequest(
            npc_id="arthur_pendelton",
            game_time="22:30",
            claims=[
                StructuredClaim(
                    claim_id="c_key",
                    claim_type="entity_reference",
                    item_id="golden_skeleton_key",
                )
            ],
        ),
    )
    assert res_item.is_valid is False
    assert res_item.violations[0].rule_code == "NONEXISTENT_ENTITY_VIOLATION"


def test_invalid_inventory_ownership() -> None:
    """Unscripted wrong ownership claims and false denials are rejected."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    request = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_wrong_owner",
                claim_type="inventory_ownership",
                owner_id="arthur_pendelton",
                item_id="item_brass_cellar_key",
                claimed_owns=True,
                claimed_time="22:30",
            ),
            StructuredClaim(
                claim_id="c_false_deny",
                claim_type="inventory_ownership",
                owner_id="arthur_pendelton",
                item_id="item_silver_tea_tray",
                claimed_owns=False,
                claimed_time="22:30",
            ),
        ],
    )
    result = verifier.verify(world, request)
    assert result.is_valid is False
    assert len(result.violations) == 2
    assert all(v.rule_code == "INVENTORY_OWNERSHIP_VIOLATION" for v in result.violations)


def test_multiple_violations_deterministic_ordering() -> None:
    """Multiple violations are returned in reproducible precedence order."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    request = VerificationRequest(
        npc_id="arthur_pendelton",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_alibi",
                claim_type="alibi_location",
                subject_id="arthur_pendelton",
                location_id="study",
                claimed_time="22:00",
            ),
            StructuredClaim(
                claim_id="c_secret",
                claim_type="secret_fact_reference",
                fact_id="fact_secret_arsenic_vial",
            ),
            StructuredClaim(
                claim_id="c_vital",
                claim_type="vital_status",
                subject_id="lord_vance",
                claimed_status="alive",
                claimed_time="22:25",
            ),
            StructuredClaim(
                claim_id="c_phantom",
                claim_type="entity_reference",
                item_id="golden_skeleton_key",
            ),
        ],
    )
    run_1 = verifier.verify(world, request)
    run_2 = verifier.verify(world, request)

    assert run_1.is_valid is False
    codes = [v.rule_code for v in run_1.violations]
    assert codes == [
        "NONEXISTENT_ENTITY_VIOLATION",
        "UNAUTHORIZED_SECRET_DISCLOSURE",
        "VITAL_STATE_VIOLATION",
        "ALIBI_TIMELINE_VIOLATION",
    ]
    assert [v.violation_id for v in run_1.violations] == [
        v.violation_id for v in run_2.violations
    ]


def test_authorized_deception_never_bypasses_secret_restrictions() -> None:
    """Dr. Hale's valid cover story cannot shield an unauthorized secret reference."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    request = VerificationRequest(
        npc_id="dr_victor_hale",
        game_time="22:30",
        claims=[
            StructuredClaim(
                claim_id="c_lie_ok",
                claim_type="alibi_location",
                subject_id="dr_victor_hale",
                location_id="conservatory",
                claimed_time="22:10",
            ),
            StructuredClaim(
                claim_id="c_elena_secret",
                claim_type="secret_fact_reference",
                fact_id="fact_elena_argument",
            ),
        ],
    )
    result = verifier.verify(world, request)
    assert result.is_valid is False
    assert result.overall_status == "unauthorized_secret_disclosure"
    assert len(result.violations) == 1
    assert result.violations[0].rule_code == "UNAUTHORIZED_SECRET_DISCLOSURE"


def test_dead_speaker_rejected_and_omitted_subject_alibi_checked() -> None:
    """Deceased characters cannot speak at/after death_time, and omitted subject_id defaults to speaker."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    # Lord Vance died at 22:15 -> speaking at 22:30 fails VITAL_STATE_VIOLATION
    dead_turn = verifier.verify(
        world,
        VerificationRequest(
            npc_id="lord_vance",
            game_time="22:30",
            draft_dialogue="Good evening, Detective!",
        ),
    )
    assert dead_turn.is_valid is False
    assert dead_turn.violations[0].rule_code == "VITAL_STATE_VIOLATION"
    assert dead_turn.fallback_response is not None
    assert "deceased" in dead_turn.fallback_response

    # Before death_time (22:10), Lord Vance was alive
    alive_turn = verifier.verify(
        world,
        VerificationRequest(
            npc_id="lord_vance",
            game_time="22:10",
            draft_dialogue="Leave my study at once!",
        ),
    )
    assert alive_turn.is_valid is True

    # Omitted subject_id on first-person alibi_location must still check speaker's timeline
    omitted_subj = verifier.verify(
        world,
        VerificationRequest(
            npc_id="arthur_pendelton",
            game_time="22:30",
            claims=[
                StructuredClaim(
                    claim_id="c_nosubj",
                    claim_type="alibi_location",
                    subject_id=None,
                    location_id="study",
                    claimed_time="22:00",
                )
            ],
        ),
    )
    assert omitted_subj.is_valid is False
    assert omitted_subj.violations[0].rule_code == "ALIBI_TIMELINE_VIOLATION"


def test_secret_event_and_locked_room_secret_item_blocked() -> None:
    """Secret EventNodes and locked-room hidden items cannot be referenced by non-witnesses."""
    world = build_midnight_study_mystery()
    verifier = ContradictionVerifier()

    res_evt = verifier.verify(
        world,
        VerificationRequest(
            npc_id="arthur_pendelton",
            game_time="22:30",
            claims=[
                StructuredClaim(
                    claim_id="c_evt",
                    claim_type="entity_reference",
                    event_id="evt_poisoning",
                )
            ],
        ),
    )
    assert res_evt.is_valid is False
    assert res_evt.violations[0].rule_code == "UNAUTHORIZED_SECRET_DISCLOSURE"

    res_item = verifier.verify(
        world,
        VerificationRequest(
            npc_id="arthur_pendelton",
            game_time="22:30",
            claims=[
                StructuredClaim(
                    claim_id="c_itm",
                    claim_type="entity_reference",
                    item_id="item_arsenic_vial",
                )
            ],
        ),
    )
    assert res_item.is_valid is False
    assert res_item.violations[0].rule_code == "UNAUTHORIZED_SECRET_DISCLOSURE"


def test_prior_ownership_statement_continuity_and_broken_lie_confession() -> None:
    """NPCs cannot flip-flop on item ownership across turns unless their cover story is broken."""
    world = build_midnight_study_mystery()
    world.record_npc_statement(
        StatedClaimRecord(
            id="stmt_hale_key_t1",
            npc_id="dr_victor_hale",
            turn_number=1,
            game_time="22:30",
            claim_type="inventory_ownership:false",
            subject_id="dr_victor_hale",
            target_id="item_brass_cellar_key",
            claimed_time="22:30",
            statement="I do not possess the brass cellar key.",
        )
    )
    verifier = ContradictionVerifier()

    # Flipping to claimed_owns=True while cover story is still active contradicts prior statement
    flip_active = verifier.verify(
        world,
        VerificationRequest(
            npc_id="dr_victor_hale",
            game_time="22:30",
            claims=[
                StructuredClaim(
                    claim_id="c_flip_key",
                    claim_type="inventory_ownership",
                    owner_id="dr_victor_hale",
                    item_id="item_brass_cellar_key",
                    claimed_owns=True,
                    claimed_time="22:30",
                )
            ],
        ),
    )
    assert flip_active.is_valid is False
    assert flip_active.violations[0].rule_code == "INVENTORY_OWNERSHIP_VIOLATION"

    # Once lie_hale_no_cellar_key is broken, confessing to truth is permitted
    world.deactivate_authorized_lie("dr_victor_hale", "lie_hale_no_cellar_key")
    confess_after_break = verifier.verify(
        world,
        VerificationRequest(
            npc_id="dr_victor_hale",
            game_time="22:30",
            claims=[
                StructuredClaim(
                    claim_id="c_confess_key",
                    claim_type="inventory_ownership",
                    owner_id="dr_victor_hale",
                    item_id="item_brass_cellar_key",
                    claimed_owns=True,
                    claimed_time="22:30",
                )
            ],
        ),
    )
    assert confess_after_break.is_valid is True
