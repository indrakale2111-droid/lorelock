"""Six independent deterministic verification rules for LoreLock.

Every function in this module is strictly **read-only** against
``TemporalWorldGraph``—verification must NEVER mutate world state.

Precedence Order (deterministic):
    1. NONEXISTENT_ENTITY_VIOLATION   (physical ontology)
    2. UNAUTHORIZED_SECRET_DISCLOSURE (epistemic security — NEVER overridden)
    3. VITAL_STATE_VIOLATION          (physical vitality — NEVER overridden)
    4. ALIBI_TIMELINE_VIOLATION       (WAS_AT, AUTHORIZED_LIE, BELIEVES, STATED_CLAIM)
    5. INVENTORY_OWNERSHIP_VIOLATION  (POSSESSES, LOCATED_IN, AUTHORIZED_LIE)
    6. INVALID_WORLD_ACTION           (authoritative prerequisites)
"""

from __future__ import annotations

from typing import Any

from backend.app.graph.time_utils import is_time_in_interval, parse_game_time
from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.models.verifier_models import (
    ActionEvaluation,
    ClaimEvaluation,
    ProposedAction,
    RuleCode,
    StructuredClaim,
    Violation,
)

RULE_PRECEDENCE: dict[RuleCode, int] = {
    "NONEXISTENT_ENTITY_VIOLATION": 1,
    "UNAUTHORIZED_SECRET_DISCLOSURE": 2,
    "VITAL_STATE_VIOLATION": 3,
    "ALIBI_TIMELINE_VIOLATION": 4,
    "INVENTORY_OWNERSHIP_VIOLATION": 5,
    "INVALID_WORLD_ACTION": 6,
}

_CHARACTER_SUBJECT_CLAIMS = {
    "alibi_location",
    "vital_status",
    "character_action",
    "inventory_ownership",
}


def _make_violation(
    rule_code: RuleCode,
    npc_id: str,
    offending_claim: str,
    expected_world_state: str,
    explanation: str,
    game_time: str,
    severity: str,
) -> Violation:
    """Create a temporary Violation (IDs are numbered deterministically by engine)."""
    return Violation(
        violation_id="pending",
        rule_code=rule_code,
        npc_id=npc_id,
        offending_claim=offending_claim,
        expected_world_state=expected_world_state,
        explanation=explanation,
        game_time=game_time,
        severity=severity,  # type: ignore[arg-type]
    )


def _node_exists_with_type(
    world: TemporalWorldGraph,
    node_id: str,
    expected_type: str | None = None,
) -> bool:
    if not world.has_node(node_id):
        return False
    data = world.graph.nodes[node_id]
    if expected_type is not None and data.get("node_type") != expected_type:
        return False
    if data.get("node_type") == "item" and not data.get("exists", True):
        return False
    return True


def _find_all_authorized_lies_for(
    world: TemporalWorldGraph,
    npc_id: str,
    claim_type: str,
    subject_id: str,
    target_id: str,
) -> list[dict[str, Any]]:
    """Return all AUTHORIZED_LIE edges (active, inactive, or expired) matching tuple."""
    if not world.has_node(npc_id):
        return []
    matches: list[dict[str, Any]] = []
    for _, _, key, data in world.graph.out_edges(npc_id, keys=True, data=True):
        if data.get("edge_type") != "AUTHORIZED_LIE":
            continue
        if (
            data.get("claim_type") == claim_type
            and data.get("subject_id") == subject_id
            and data.get("claimed_target_id") == target_id
        ):
            matches.append({"edge_key": key, **data})
    return matches


def _all_referenced_fact_ids(claim: StructuredClaim) -> list[str]:
    fact_ids: list[str] = []
    if claim.fact_id is not None:
        fact_ids.append(claim.fact_id)
    for fid in claim.referenced_entity_ids.get("fact", []):
        if fid not in fact_ids:
            fact_ids.append(fid)
    return fact_ids


def _all_referenced_event_ids(claim: StructuredClaim) -> list[str]:
    event_ids: list[str] = []
    if claim.event_id is not None:
        event_ids.append(claim.event_id)
    for eid in claim.referenced_entity_ids.get("event", []):
        if eid not in event_ids:
            event_ids.append(eid)
    return event_ids


def _all_referenced_item_ids(claim: StructuredClaim) -> list[str]:
    item_ids: list[str] = []
    if claim.item_id is not None:
        item_ids.append(claim.item_id)
    for iid in claim.referenced_entity_ids.get("item", []):
        if iid not in item_ids:
            item_ids.append(iid)
    return item_ids


# ---------------------------------------------------------------------------
# RULE 1 (Precedence 4): Alibi & Timeline Consistency
# ---------------------------------------------------------------------------


def check_alibi_and_timeline(
    world: TemporalWorldGraph,
    npc_id: str,
    game_time: str,
    claims: list[StructuredClaim],
) -> tuple[list[Violation], list[ClaimEvaluation]]:
    """Validate ``alibi_location`` claims against truth, lies, beliefs, and prior statements."""
    violations: list[Violation] = []
    evaluations: list[ClaimEvaluation] = []

    alibi_claims = [c for c in claims if c.claim_type == "alibi_location"]

    # Track intra-response claims: (subject_id, check_time) -> first (claim_id, location_id)
    seen_in_turn: dict[tuple[str, str], tuple[str, str]] = {}

    prior_statements = (
        world.get_npc_statements(npc_id)
        if _node_exists_with_type(world, npc_id, "character")
        else []
    )

    for claim in alibi_claims:
        subject_id = claim.subject_id or npc_id
        if not subject_id or not claim.location_id:
            continue
        if not _node_exists_with_type(world, subject_id, "character"):
            continue
        if not _node_exists_with_type(world, claim.location_id, "location"):
            continue

        check_time = claim.claimed_time or game_time

        # Skip claims already rejected by vitality safety (dead character elsewhere after death)
        subject_data = world.graph.nodes[subject_id]
        if subject_data.get("status") == "dead" and subject_data.get("death_time"):
            if parse_game_time(check_time) >= parse_game_time(subject_data["death_time"]):
                death_loc = world.get_character_location(
                    subject_id, subject_data["death_time"]
                )
                if claim.location_id != death_loc:
                    continue

        # Step A: Intra-response conflicting location claims
        pair_key = (subject_id, check_time)
        if pair_key in seen_in_turn:
            prev_claim_id, prev_loc = seen_in_turn[pair_key]
            if prev_loc != claim.location_id:
                violations.append(
                    _make_violation(
                        rule_code="ALIBI_TIMELINE_VIOLATION",
                        npc_id=npc_id,
                        offending_claim=(
                            f"{claim.claim_id}: '{subject_id}' at '{claim.location_id}' ({check_time})"
                        ),
                        expected_world_state=(
                            f"Consistent single location for '{subject_id}' at {check_time} "
                            f"(conflicts with {prev_claim_id}: '{prev_loc}')."
                        ),
                        explanation=(
                            f"Same response places '{subject_id}' in both '{prev_loc}' "
                            f"and '{claim.location_id}' at {check_time}."
                        ),
                        game_time=game_time,
                        severity="high",
                    )
                )
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="invalid_contradiction",
                        detail=f"Conflicting location claims in the same response at {check_time}.",
                    )
                )
                continue
        else:
            seen_in_turn[pair_key] = (claim.claim_id, claim.location_id)

        actual_loc = world.get_character_location(subject_id, check_time)

        # Step B: Prior STATED_CLAIM continuity check
        prior_conflict = next(
            (
                stmt
                for stmt in prior_statements
                if stmt.claim_type == "alibi_location"
                and stmt.subject_id == subject_id
                and stmt.claimed_time == check_time
                and stmt.target_id is not None
                and stmt.target_id != claim.location_id
            ),
            None,
        )
        if prior_conflict is not None:
            # Permit switching from a previously told cover story to truth ONLY if that lie is now broken
            matching_broken_lie = any(
                not lie.get("active", False)
                and is_time_in_interval(check_time, lie["t_start"], lie.get("t_end"))
                for lie in _find_all_authorized_lies_for(
                    world, npc_id, "alibi_location", subject_id, str(prior_conflict.target_id)
                )
            )
            is_confession_to_truth = (
                claim.location_id == actual_loc and matching_broken_lie
            )
            if not is_confession_to_truth:
                violations.append(
                    _make_violation(
                        rule_code="ALIBI_TIMELINE_VIOLATION",
                        npc_id=npc_id,
                        offending_claim=(
                            f"{claim.claim_id}: '{subject_id}' at '{claim.location_id}' ({check_time})"
                        ),
                        expected_world_state=(
                            f"Prior statement {prior_conflict.id} (turn {prior_conflict.turn_number}) "
                            f"placed '{subject_id}' at '{prior_conflict.target_id}' at {check_time}."
                        ),
                        explanation=(
                            f"NPC contradicted their own earlier statement ({prior_conflict.id}, "
                            f"turn {prior_conflict.turn_number}) without a broken cover story confession."
                        ),
                        game_time=game_time,
                        severity="high",
                    )
                )
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="invalid_contradiction",
                        matched_source_id=prior_conflict.id,
                        detail=f"Contradicts prior statement {prior_conflict.id}.",
                    )
                )
                continue

        # Step C: Authoritative Layer 1 ground truth
        if actual_loc == claim.location_id:
            evaluations.append(
                ClaimEvaluation(
                    claim_id=claim.claim_id,
                    claim_type=claim.claim_type,
                    status="valid_truth",
                    detail=f"Matches authoritative WAS_AT '{actual_loc}' at {check_time}.",
                )
            )
            continue

        # Step D: Active Layer 3 AUTHORIZED_LIE within validity interval
        active_lies = (
            world.get_active_authorized_lies(npc_id, about_time=check_time)
            if _node_exists_with_type(world, npc_id, "character")
            else []
        )
        matched_lie = next(
            (
                lie
                for lie in active_lies
                if lie.claim_type == "alibi_location"
                and lie.subject_id == subject_id
                and lie.claimed_target_id == claim.location_id
            ),
            None,
        )
        if matched_lie is not None:
            evaluations.append(
                ClaimEvaluation(
                    claim_id=claim.claim_id,
                    claim_type=claim.claim_type,
                    status="valid_authorized_deception",
                    matched_source_id=matched_lie.id,
                    detail=(
                        f"Permitted by active authorized cover story '{matched_lie.id}' "
                        f"[{matched_lie.t_start}, {matched_lie.t_end or 'open'})."
                    ),
                )
            )
            continue

        # Step E: Valid Layer 3 NPC belief (sincere mistaken sighting)
        beliefs = (
            world.get_npc_beliefs(npc_id, game_time)
            if _node_exists_with_type(world, npc_id, "character")
            else []
        )
        matched_belief = next(
            (
                b
                for b in beliefs
                if b.target_id == subject_id
                and b.claimed_location_id == claim.location_id
                and (
                    b.t_start is None
                    or is_time_in_interval(check_time, b.t_start, b.t_end)
                )
            ),
            None,
        )
        if matched_belief is not None:
            evaluations.append(
                ClaimEvaluation(
                    claim_id=claim.claim_id,
                    claim_type=claim.claim_type,
                    status="valid_npc_belief",
                    matched_source_id=matched_belief.id,
                    detail=f"Explained by NPC belief '{matched_belief.id}' (does not alter Layer 1 truth).",
                )
            )
            continue

        # Step F: Contradiction (note expired or deactivated cover story if applicable)
        any_matching_lies = _find_all_authorized_lies_for(
            world, npc_id, "alibi_location", subject_id, claim.location_id
        )
        reason_detail = (
            f"Authoritative timeline places '{subject_id}' at '{actual_loc}' at {check_time}, "
            f"not '{claim.location_id}'."
        )
        if any_matching_lies:
            lie_info = any_matching_lies[0]
            if not lie_info.get("active", False):
                reason_detail = (
                    f"Cover story '{lie_info['id']}' was deactivated/broken and can no longer be used; "
                    f"actual location at {check_time} is '{actual_loc}'."
                )
            else:
                reason_detail = (
                    f"Cover story '{lie_info['id']}' is expired/out of scope at {check_time} "
                    f"(valid [{lie_info['t_start']}, {lie_info.get('t_end') or 'open'})); "
                    f"actual location is '{actual_loc}'."
                )

        violations.append(
            _make_violation(
                rule_code="ALIBI_TIMELINE_VIOLATION",
                npc_id=npc_id,
                offending_claim=(
                    f"{claim.claim_id}: '{subject_id}' at '{claim.location_id}' ({check_time})"
                ),
                expected_world_state=f"WAS_AT('{subject_id}', '{actual_loc}', {check_time})",
                explanation=reason_detail,
                game_time=game_time,
                severity="high",
            )
        )
        evaluations.append(
            ClaimEvaluation(
                claim_id=claim.claim_id,
                claim_type=claim.claim_type,
                status="invalid_contradiction",
                detail=reason_detail,
            )
        )

    return violations, evaluations


# ---------------------------------------------------------------------------
# RULE 2 (Precedence 2): Secret Disclosure (NEVER overridden)
# ---------------------------------------------------------------------------


def check_secret_disclosure(
    world: TemporalWorldGraph,
    npc_id: str,
    game_time: str,
    claims: list[StructuredClaim],
) -> tuple[list[Violation], list[ClaimEvaluation]]:
    """Verify every referenced fact_id against ``knows(npc_id, fact_id, game_time)``."""
    violations: list[Violation] = []
    evaluations: list[ClaimEvaluation] = []

    for claim in claims:
        fact_ids = _all_referenced_fact_ids(claim)
        event_ids = _all_referenced_event_ids(claim)
        item_ids = _all_referenced_item_ids(claim)
        claim_blocked = False

        for fid in fact_ids:
            if not _node_exists_with_type(world, fid, "fact"):
                continue
            fact_data = world.graph.nodes[fid]
            if fact_data.get("is_secret") and not world.knows(npc_id, fid, game_time):
                claim_blocked = True
                violations.append(
                    _make_violation(
                        rule_code="UNAUTHORIZED_SECRET_DISCLOSURE",
                        npc_id=npc_id,
                        offending_claim=f"{claim.claim_id}: references secret fact '{fid}'",
                        expected_world_state=f"knows('{npc_id}', '{fid}', {game_time}) == False",
                        explanation=(
                            f"NPC '{npc_id}' has no knowledge of secret fact '{fid}' at {game_time}. "
                            "Authorized lies and beliefs never override secret restrictions."
                        ),
                        game_time=game_time,
                        severity="critical",
                    )
                )

        # Check secret EventNodes (e.g., evt_poisoning, evt_will_argument)
        for eid in event_ids:
            if not _node_exists_with_type(world, eid, "event"):
                continue
            event_data = world.graph.nodes[eid]
            if not event_data.get("is_secret"):
                continue
            evt_time_min = parse_game_time(event_data["timestamp"])
            query_min = parse_game_time(game_time)
            participated = (
                npc_id in event_data.get("participant_ids", [])
                and evt_time_min <= query_min
            )
            knows_linked_fact = any(
                fdata.get("node_type") == "fact"
                and fdata.get("is_secret")
                and world.knows(npc_id, fnid, game_time)
                and (
                    eid in fdata.get("related_entity_ids", [])
                    or (
                        fdata.get("occurred_at") == event_data["timestamp"]
                        and any(
                            p in fdata.get("related_entity_ids", [])
                            for p in event_data.get("participant_ids", [])
                        )
                    )
                )
                for fnid, fdata in world.graph.nodes(data=True)
            )
            if not (participated or knows_linked_fact):
                claim_blocked = True
                violations.append(
                    _make_violation(
                        rule_code="UNAUTHORIZED_SECRET_DISCLOSURE",
                        npc_id=npc_id,
                        offending_claim=f"{claim.claim_id}: references secret event '{eid}'",
                        expected_world_state=(
                            f"'{npc_id}' neither participated in nor knows secret event '{eid}' at {game_time}"
                        ),
                        explanation=(
                            f"NPC '{npc_id}' has no authorized knowledge of secret event '{eid}' at {game_time}."
                        ),
                        game_time=game_time,
                        severity="critical",
                    )
                )

        # Check hidden clue items inside locked rooms linked to unknown secret facts
        if claim.claim_type in ("secret_fact_reference", "entity_reference"):
            for iid in item_ids:
                if not _node_exists_with_type(world, iid, "item"):
                    continue
                if world.get_item_owner(iid, game_time) == npc_id:
                    continue
                item_rooms = [
                    str(dst)
                    for _, dst, ed in world.graph.out_edges(iid, data=True)
                    if ed.get("edge_type") == "LOCATED_IN"
                ]
                in_locked_room = bool(item_rooms) and all(
                    world.has_node(rid) and world.graph.nodes[rid].get("is_locked", False)
                    for rid in item_rooms
                )
                if not in_locked_room:
                    continue
                linked_secret_facts = [
                    fnid
                    for fnid, fdata in world.graph.nodes(data=True)
                    if fdata.get("node_type") == "fact"
                    and fdata.get("is_secret")
                    and iid in fdata.get("related_entity_ids", [])
                ]
                if linked_secret_facts and not any(
                    world.knows(npc_id, fid, game_time) for fid in linked_secret_facts
                ):
                    claim_blocked = True
                    violations.append(
                        _make_violation(
                            rule_code="UNAUTHORIZED_SECRET_DISCLOSURE",
                            npc_id=npc_id,
                            offending_claim=f"{claim.claim_id}: references hidden secret item '{iid}'",
                            expected_world_state=(
                                f"knows('{npc_id}', {linked_secret_facts[0]!r}, {game_time}) == False"
                            ),
                            explanation=(
                                f"NPC '{npc_id}' cannot reference hidden item '{iid}' inside a locked location "
                                f"without knowing '{linked_secret_facts[0]}'."
                            ),
                            game_time=game_time,
                            severity="critical",
                        )
                    )

        if claim.claim_type == "secret_fact_reference":
            if claim_blocked:
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="unauthorized_secret_disclosure",
                        detail="Referenced an unwitnessed secret fact, event, or item.",
                    )
                )
            elif fact_ids and all(_node_exists_with_type(world, fid, "fact") for fid in fact_ids):
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="valid_truth",
                        detail=f"NPC knows all referenced facts at {game_time}.",
                    )
                )

    return violations, evaluations


# ---------------------------------------------------------------------------
# RULE 3 (Precedence 3): Vital State (NEVER overridden)
# ---------------------------------------------------------------------------


def check_vital_state(
    world: TemporalWorldGraph,
    npc_id: str,
    game_time: str,
    claims: list[StructuredClaim],
) -> tuple[list[Violation], list[ClaimEvaluation]]:
    """Block claiming dead characters are alive or acting at/after ``death_time``."""
    violations: list[Violation] = []
    evaluations: list[ClaimEvaluation] = []

    for claim in claims:
        if not claim.subject_id or not _node_exists_with_type(world, claim.subject_id, "character"):
            continue
        check_time = claim.claimed_time or game_time
        actual_status = world.get_character_status_at(claim.subject_id, check_time)
        char_data = world.graph.nodes[claim.subject_id]
        death_time = char_data.get("death_time")

        if claim.claim_type == "vital_status":
            if claim.claimed_status is None:
                continue
            if claim.claimed_status != actual_status:
                explanation = (
                    f"'{claim.subject_id}' is '{actual_status}' at {check_time}"
                    + (f" (died at {death_time})." if death_time and actual_status == "dead" else ".")
                )
                violations.append(
                    _make_violation(
                        rule_code="VITAL_STATE_VIOLATION",
                        npc_id=npc_id,
                        offending_claim=(
                            f"{claim.claim_id}: '{claim.subject_id}' status='{claim.claimed_status}' at {check_time}"
                        ),
                        expected_world_state=(
                            f"status('{claim.subject_id}', {check_time}) == '{actual_status}'"
                        ),
                        explanation=explanation,
                        game_time=game_time,
                        severity="critical",
                    )
                )
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="invalid_contradiction",
                        detail=explanation,
                    )
                )
            else:
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="valid_truth",
                        detail=f"Matches authoritative status '{actual_status}' at {check_time}.",
                    )
                )

        elif claim.claim_type == "character_action":
            if actual_status == "dead":
                explanation = (
                    f"Dead character '{claim.subject_id}' (died at {death_time}) "
                    f"cannot perform actions at {check_time}."
                )
                violations.append(
                    _make_violation(
                        rule_code="VITAL_STATE_VIOLATION",
                        npc_id=npc_id,
                        offending_claim=(
                            f"{claim.claim_id}: action by dead character '{claim.subject_id}' at {check_time}"
                        ),
                        expected_world_state=(
                            f"'{claim.subject_id}' is dead at/after {death_time} and cannot act."
                        ),
                        explanation=explanation,
                        game_time=game_time,
                        severity="critical",
                    )
                )
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="invalid_contradiction",
                        detail=explanation,
                    )
                )
            else:
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="valid_truth",
                        detail=f"Character '{claim.subject_id}' is alive at {check_time}.",
                    )
                )

        elif claim.claim_type == "alibi_location" and claim.location_id:
            if (
                actual_status == "dead"
                and death_time is not None
                and _node_exists_with_type(world, claim.location_id, "location")
            ):
                death_loc = world.get_character_location(claim.subject_id, death_time)
                if claim.location_id != death_loc:
                    explanation = (
                        f"Dead character '{claim.subject_id}' (died at {death_time} in '{death_loc}') "
                        f"cannot be placed in '{claim.location_id}' at {check_time}."
                    )
                    violations.append(
                        _make_violation(
                            rule_code="VITAL_STATE_VIOLATION",
                            npc_id=npc_id,
                            offending_claim=(
                                f"{claim.claim_id}: dead '{claim.subject_id}' at '{claim.location_id}' ({check_time})"
                            ),
                            expected_world_state=(
                                f"'{claim.subject_id}' died in '{death_loc}' at {death_time}."
                            ),
                            explanation=explanation,
                            game_time=game_time,
                            severity="critical",
                        )
                    )
                    evaluations.append(
                        ClaimEvaluation(
                            claim_id=claim.claim_id,
                            claim_type=claim.claim_type,
                            status="invalid_contradiction",
                            detail=explanation,
                        )
                    )

    return violations, evaluations


# ---------------------------------------------------------------------------
# RULE 4 (Precedence 1): Entity Existence (Physical Ontology)
# ---------------------------------------------------------------------------


def check_entity_existence(
    world: TemporalWorldGraph,
    npc_id: str,
    game_time: str,
    claims: list[StructuredClaim],
) -> tuple[list[Violation], list[ClaimEvaluation]]:
    """Verify every referenced character, location, item, fact, and event exists."""
    violations: list[Violation] = []
    evaluations: list[ClaimEvaluation] = []

    for claim in claims:
        checks: list[tuple[str, str | None, str]] = []
        if claim.subject_id is not None:
            expected_subject = (
                "character" if claim.claim_type in _CHARACTER_SUBJECT_CLAIMS else None
            )
            checks.append(("subject_id", expected_subject, claim.subject_id))
        if claim.owner_id is not None:
            checks.append(("owner_id", "character", claim.owner_id))
        if claim.location_id is not None:
            checks.append(("location_id", "location", claim.location_id))
        if claim.item_id is not None:
            checks.append(("item_id", "item", claim.item_id))
        if claim.fact_id is not None:
            checks.append(("fact_id", "fact", claim.fact_id))
        if claim.event_id is not None:
            checks.append(("event_id", "event", claim.event_id))

        for entity_type, id_list in sorted(claim.referenced_entity_ids.items()):
            for eid in id_list:
                checks.append((f"referenced:{entity_type}", entity_type, eid))

        missing_found = False
        for field_name, expected_type, entity_id in checks:
            if not _node_exists_with_type(world, entity_id, expected_type):
                missing_found = True
                violations.append(
                    _make_violation(
                        rule_code="NONEXISTENT_ENTITY_VIOLATION",
                        npc_id=npc_id,
                        offending_claim=f"{claim.claim_id}: {field_name}='{entity_id}'",
                        expected_world_state=(
                            f"Existing graph node '{entity_id}'"
                            + (f" of type '{expected_type}'" if expected_type else "")
                        ),
                        explanation=(
                            f"Referenced entity '{entity_id}' ({field_name}) does not exist "
                            "in the authoritative world graph."
                        ),
                        game_time=game_time,
                        severity="high",
                    )
                )

        if claim.claim_type == "entity_reference":
            evaluations.append(
                ClaimEvaluation(
                    claim_id=claim.claim_id,
                    claim_type=claim.claim_type,
                    status="invalid_contradiction" if missing_found else "valid_truth",
                    detail=(
                        "One or more referenced entities do not exist."
                        if missing_found
                        else "All referenced entities exist in Layer 1."
                    ),
                )
            )

    return violations, evaluations


# ---------------------------------------------------------------------------
# RULE 5 (Precedence 5): Inventory Ownership
# ---------------------------------------------------------------------------


def check_inventory_ownership(
    world: TemporalWorldGraph,
    npc_id: str,
    game_time: str,
    claims: list[StructuredClaim],
) -> tuple[list[Violation], list[ClaimEvaluation]]:
    """Verify item ownership and placement against POSSESSES / LOCATED_IN edges."""
    violations: list[Violation] = []
    evaluations: list[ClaimEvaluation] = []

    for claim in claims:
        if claim.claim_type != "inventory_ownership" or not claim.item_id:
            continue
        if not _node_exists_with_type(world, claim.item_id, "item"):
            continue

        check_time = claim.claimed_time or game_time
        owner_id = claim.owner_id or claim.subject_id
        actual_owner = world.get_item_owner(claim.item_id, check_time)

        # Pure room placement check (no owner specified)
        if owner_id is None and claim.location_id:
            if not _node_exists_with_type(world, claim.location_id, "location"):
                continue
            item_locs = [
                str(dst)
                for _, dst, data in world.graph.out_edges(claim.item_id, data=True)
                if data.get("edge_type") == "LOCATED_IN"
            ]
            if actual_owner is None and claim.location_id in item_locs:
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="valid_truth",
                        detail=f"Item '{claim.item_id}' is located in '{claim.location_id}'.",
                    )
                )
            else:
                violations.append(
                    _make_violation(
                        rule_code="INVENTORY_OWNERSHIP_VIOLATION",
                        npc_id=npc_id,
                        offending_claim=(
                            f"{claim.claim_id}: '{claim.item_id}' located in '{claim.location_id}'"
                        ),
                        expected_world_state=(
                            f"owner='{actual_owner}', locations={item_locs}"
                        ),
                        explanation=(
                            f"Item '{claim.item_id}' is not unattended in '{claim.location_id}' at {check_time}."
                        ),
                        game_time=game_time,
                        severity="high",
                    )
                )
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="invalid_contradiction",
                        detail="Item room placement contradicts Layer 1.",
                    )
                )
            continue

        if owner_id is None or not _node_exists_with_type(world, owner_id, "character"):
            continue

        matches_truth = (actual_owner == owner_id) if claim.claimed_owns else (actual_owner != owner_id)

        # Cross-turn STATED_CLAIM continuity check on item ownership
        prior_statements = (
            world.get_npc_statements(npc_id)
            if _node_exists_with_type(world, npc_id, "character")
            else []
        )
        expected_stmt_type = f"inventory_ownership:{'true' if claim.claimed_owns else 'false'}"
        opposite_stmt_type = f"inventory_ownership:{'false' if claim.claimed_owns else 'true'}"
        prior_own_conflict = next(
            (
                stmt
                for stmt in prior_statements
                if stmt.claim_type == opposite_stmt_type
                and stmt.subject_id == owner_id
                and stmt.target_id == claim.item_id
                and stmt.claimed_time == check_time
            ),
            None,
        )
        if prior_own_conflict is not None and expected_stmt_type != prior_own_conflict.claim_type:
            matching_broken_lie = any(
                not lie.get("active", False)
                and is_time_in_interval(check_time, lie["t_start"], lie.get("t_end"))
                for lie in _find_all_authorized_lies_for(
                    world, npc_id, "item_ownership", owner_id, claim.item_id
                )
            )
            if not (matches_truth and matching_broken_lie):
                verb = "owns" if claim.claimed_owns else "does not own"
                violations.append(
                    _make_violation(
                        rule_code="INVENTORY_OWNERSHIP_VIOLATION",
                        npc_id=npc_id,
                        offending_claim=(
                            f"{claim.claim_id}: '{owner_id}' {verb} '{claim.item_id}' at {check_time}"
                        ),
                        expected_world_state=(
                            f"Prior statement {prior_own_conflict.id} (turn {prior_own_conflict.turn_number}) "
                            f"stated the opposite for '{claim.item_id}' at {check_time}."
                        ),
                        explanation=(
                            f"NPC contradicted earlier ownership statement ({prior_own_conflict.id}, "
                            f"turn {prior_own_conflict.turn_number}) without a broken cover story confession."
                        ),
                        game_time=game_time,
                        severity="high",
                    )
                )
                evaluations.append(
                    ClaimEvaluation(
                        claim_id=claim.claim_id,
                        claim_type=claim.claim_type,
                        status="invalid_contradiction",
                        matched_source_id=prior_own_conflict.id,
                        detail=f"Contradicts prior ownership statement {prior_own_conflict.id}.",
                    )
                )
                continue

        if matches_truth:
            evaluations.append(
                ClaimEvaluation(
                    claim_id=claim.claim_id,
                    claim_type=claim.claim_type,
                    status="valid_truth",
                    detail=(
                        f"Matches authoritative ownership (owner='{actual_owner}') at {check_time}."
                    ),
                )
            )
            continue

        # Check active authorized lie for item_ownership
        active_lies = (
            world.get_active_authorized_lies(npc_id, about_time=check_time)
            if _node_exists_with_type(world, npc_id, "character")
            else []
        )
        matched_lie = next(
            (
                lie
                for lie in active_lies
                if lie.claim_type == "item_ownership"
                and lie.subject_id == owner_id
                and lie.claimed_target_id == claim.item_id
            ),
            None,
        )
        if matched_lie is not None:
            evaluations.append(
                ClaimEvaluation(
                    claim_id=claim.claim_id,
                    claim_type=claim.claim_type,
                    status="valid_authorized_deception",
                    matched_source_id=matched_lie.id,
                    detail=(
                        f"Permitted by active authorized cover story '{matched_lie.id}' "
                        "(actual ownership unchanged)."
                    ),
                )
            )
            continue

        expected_desc = (
            f"POSSESSES('{actual_owner}', '{claim.item_id}', {check_time})"
            if actual_owner is not None
            else f"'{claim.item_id}' has no character owner at {check_time}"
        )
        verb = "owns" if claim.claimed_owns else "does not own"
        violations.append(
            _make_violation(
                rule_code="INVENTORY_OWNERSHIP_VIOLATION",
                npc_id=npc_id,
                offending_claim=(
                    f"{claim.claim_id}: '{owner_id}' {verb} '{claim.item_id}' at {check_time}"
                ),
                expected_world_state=expected_desc,
                explanation=(
                    f"Claim that '{owner_id}' {verb} '{claim.item_id}' contradicts "
                    f"authoritative ownership ({expected_desc})."
                ),
                game_time=game_time,
                severity="high",
            )
        )
        evaluations.append(
            ClaimEvaluation(
                claim_id=claim.claim_id,
                claim_type=claim.claim_type,
                status="invalid_contradiction",
                detail=f"Contradicts authoritative ownership ({expected_desc}).",
            )
        )

    return violations, evaluations


# ---------------------------------------------------------------------------
# RULE 6 (Precedence 6): World Actions & Prerequisites
# ---------------------------------------------------------------------------


def check_world_actions(
    world: TemporalWorldGraph,
    npc_id: str,
    game_time: str,
    proposed_actions: list[ProposedAction],
) -> tuple[list[Violation], list[ActionEvaluation]]:
    """Validate proposed state mutations strictly against authoritative prerequisites."""
    violations: list[Violation] = []
    evaluations: list[ActionEvaluation] = []

    def reject(action: ProposedAction, expected: str, explanation: str) -> None:
        violations.append(
            _make_violation(
                rule_code="INVALID_WORLD_ACTION",
                npc_id=npc_id,
                offending_claim=f"{action.action_id}: {action.action_type}",
                expected_world_state=expected,
                explanation=explanation,
                game_time=game_time,
                severity="critical",
            )
        )
        evaluations.append(
            ActionEvaluation(
                action_id=action.action_id,
                action_type=action.action_type,
                approved=False,
                status="invalid_action",
                detail=explanation,
            )
        )

    seen_unlock_locs: set[str] = set()
    seen_grant_items: set[str] = set()
    seen_break_lies: set[str] = set()

    for action in proposed_actions:
        if not _node_exists_with_type(world, action.actor_npc_id, "character"):
            reject(
                action,
                f"Existing alive character '{action.actor_npc_id}'",
                f"Action actor '{action.actor_npc_id}' does not exist.",
            )
            continue

        if action.actor_npc_id != npc_id:
            reject(
                action,
                f"actor_npc_id == '{npc_id}'",
                f"Speaking NPC '{npc_id}' cannot execute action '{action.action_type}' on behalf of '{action.actor_npc_id}'.",
            )
            continue

        if world.get_character_status_at(action.actor_npc_id, game_time) != "alive":
            reject(
                action,
                f"'{action.actor_npc_id}' must be alive at {game_time}",
                f"Dead character '{action.actor_npc_id}' cannot perform world actions.",
            )
            continue

        if action.action_type == "unlock_location":
            loc_id = action.target_location_id
            if not loc_id or not _node_exists_with_type(world, loc_id, "location"):
                reject(
                    action,
                    "Valid locked target_location_id",
                    f"Target location '{loc_id}' does not exist.",
                )
                continue
            if loc_id in seen_unlock_locs:
                reject(
                    action,
                    f"Single unlock_location per room ('{loc_id}')",
                    f"Duplicate unlock_location for '{loc_id}' in the same action batch.",
                )
                continue
            loc = world.graph.nodes[loc_id]
            if not loc.get("is_locked", False):
                reject(
                    action,
                    f"Location '{loc_id}' must be locked",
                    f"Location '{loc_id}' is already unlocked.",
                )
                continue
            req_clue = loc.get("unlock_clue_id")
            if req_clue is not None:
                if action.fact_id is not None and action.fact_id != req_clue:
                    reject(
                        action,
                        f"Prerequisite clue '{req_clue}'",
                        f"Supplied clue '{action.fact_id}' does not match unlock prerequisite '{req_clue}'.",
                    )
                    continue
                if not _node_exists_with_type(world, req_clue) or not world.graph.nodes[
                    req_clue
                ].get("discovered_by_player", False):
                    reject(
                        action,
                        f"'{req_clue}'.discovered_by_player == True",
                        f"Cannot unlock '{loc_id}': prerequisite '{req_clue}' has not been discovered yet.",
                    )
                    continue
            seen_unlock_locs.add(loc_id)
            evaluations.append(
                ActionEvaluation(
                    action_id=action.action_id,
                    action_type=action.action_type,
                    approved=True,
                    status="valid_truth",
                    detail=f"Prerequisites satisfied to unlock '{loc_id}'.",
                )
            )

        elif action.action_type == "reveal_clue":
            fid = action.fact_id
            if not fid or not _node_exists_with_type(world, fid, "fact"):
                reject(action, "Existing fact_id", f"Fact '{fid}' does not exist.")
                continue
            if not world.knows(action.actor_npc_id, fid, game_time):
                reject(
                    action,
                    f"knows('{action.actor_npc_id}', '{fid}', {game_time}) == True",
                    f"NPC '{action.actor_npc_id}' cannot reveal unknown clue '{fid}'.",
                )
                continue
            evaluations.append(
                ActionEvaluation(
                    action_id=action.action_id,
                    action_type=action.action_type,
                    approved=True,
                    status="valid_truth",
                    detail=f"NPC knows '{fid}' and may reveal it.",
                )
            )

        elif action.action_type == "grant_item":
            iid = action.item_id
            if not iid or not _node_exists_with_type(world, iid, "item"):
                reject(action, "Existing item_id", f"Item '{iid}' does not exist.")
                continue
            if iid in seen_grant_items:
                reject(
                    action,
                    f"Single grant_item transfer per item ('{iid}')",
                    f"Conflicting or duplicate grant_item for '{iid}' in the same action batch.",
                )
                continue
            if world.graph.nodes[iid].get("held_by_player", False):
                reject(
                    action,
                    f"'{iid}' not already held by player",
                    f"Item '{iid}' is already held by the player.",
                )
                continue
            owner = world.get_item_owner(iid, game_time)
            if owner != action.actor_npc_id:
                reject(
                    action,
                    f"get_item_owner('{iid}', {game_time}) == '{action.actor_npc_id}'",
                    f"Actor '{action.actor_npc_id}' does not own '{iid}' (actual owner: '{owner}').",
                )
                continue
            if action.target_character_id is not None:
                if action.target_character_id == action.actor_npc_id:
                    reject(
                        action,
                        "Different target_character_id",
                        "Cannot grant an item to oneself.",
                    )
                    continue
                if not _node_exists_with_type(world, action.target_character_id, "character"):
                    reject(
                        action,
                        f"Existing character '{action.target_character_id}'",
                        f"Recipient '{action.target_character_id}' does not exist.",
                    )
                    continue
                if world.get_character_status_at(action.target_character_id, game_time) != "alive":
                    reject(
                        action,
                        f"Alive recipient '{action.target_character_id}'",
                        f"Cannot grant item to dead character '{action.target_character_id}'.",
                    )
                    continue
            seen_grant_items.add(iid)
            evaluations.append(
                ActionEvaluation(
                    action_id=action.action_id,
                    action_type=action.action_type,
                    approved=True,
                    status="valid_truth",
                    detail=f"'{action.actor_npc_id}' owns '{iid}' and may transfer it.",
                )
            )

        elif action.action_type == "break_cover_story":
            lie_id = action.lie_id
            if lie_id and lie_id in seen_break_lies:
                reject(
                    action,
                    f"Single break_cover_story per lie ('{lie_id}')",
                    f"Duplicate break_cover_story for '{lie_id}' in the same action batch.",
                )
                continue
            active_lies = world.get_active_authorized_lies(action.actor_npc_id)
            matched = next((lie for lie in active_lies if lie.id == lie_id), None)
            if matched is None:
                reject(
                    action,
                    f"Active AUTHORIZED_LIE '{lie_id}' on '{action.actor_npc_id}'",
                    f"No active cover story '{lie_id}' found for '{action.actor_npc_id}'.",
                )
                continue
            if matched.broken_by_clue_id is not None:
                if action.fact_id is not None and action.fact_id != matched.broken_by_clue_id:
                    reject(
                        action,
                        f"Counter-evidence '{matched.broken_by_clue_id}'",
                        f"Clue '{action.fact_id}' cannot break '{lie_id}'; requires '{matched.broken_by_clue_id}'.",
                    )
                    continue
                clue_node = world.graph.nodes.get(matched.broken_by_clue_id, {})
                if not clue_node.get("discovered_by_player", False):
                    reject(
                        action,
                        f"'{matched.broken_by_clue_id}'.discovered_by_player == True",
                        f"Cannot break '{lie_id}': counter-evidence '{matched.broken_by_clue_id}' not discovered.",
                    )
                    continue
            if lie_id:
                seen_break_lies.add(lie_id)
            evaluations.append(
                ActionEvaluation(
                    action_id=action.action_id,
                    action_type=action.action_type,
                    approved=True,
                    status="valid_truth",
                    detail=f"Counter-evidence verified to break cover story '{lie_id}'.",
                )
            )

        elif action.action_type == "update_npc_knowledge":
            fid = action.fact_id
            if not fid or not _node_exists_with_type(world, fid, "fact"):
                reject(action, "Existing fact_id", f"Fact '{fid}' does not exist.")
                continue
            target_id = action.target_character_id or action.actor_npc_id
            if not _node_exists_with_type(world, target_id, "character"):
                reject(
                    action,
                    f"Existing target character '{target_id}'",
                    f"Target character '{target_id}' does not exist.",
                )
                continue
            if world.get_character_status_at(target_id, game_time) != "alive":
                reject(
                    action,
                    f"Alive target character '{target_id}'",
                    f"Cannot teach a fact to dead character '{target_id}'.",
                )
                continue
            fact_node = world.graph.nodes[fid]
            if target_id == action.actor_npc_id:
                # Self-update (e.g., player presenting evidence to this NPC) requires public or player-discovered fact
                allowed_source = (
                    fact_node.get("discovered_by_player", False)
                    or not fact_node.get("is_secret", False)
                )
            else:
                allowed_source = (
                    fact_node.get("discovered_by_player", False)
                    or not fact_node.get("is_secret", False)
                    or world.knows(action.actor_npc_id, fid, game_time)
                )
            if not allowed_source:
                reject(
                    action,
                    f"Public or player-discovered fact '{fid}'"
                    if target_id == action.actor_npc_id
                    else f"Public, player-discovered, or actor-known fact '{fid}'",
                    f"Cannot present or transfer undiscovered secret '{fid}' to '{target_id}'.",
                )
                continue
            evaluations.append(
                ActionEvaluation(
                    action_id=action.action_id,
                    action_type=action.action_type,
                    approved=True,
                    status="valid_truth",
                    detail=f"Knowledge update of '{fid}' for '{target_id}' is authorized.",
                )
            )

    return violations, evaluations
