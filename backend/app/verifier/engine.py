"""Deterministic ContradictionVerifier orchestrating all six rules."""

from __future__ import annotations

from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.models.verifier_models import (
    ActionEvaluation,
    ClaimEvaluation,
    VerificationRequest,
    VerificationResult,
    VerificationStatus,
    Violation,
)
from backend.app.verifier.fallback import generate_safe_fallback
from backend.app.verifier.rules import (
    RULE_PRECEDENCE,
    check_alibi_and_timeline,
    check_entity_existence,
    check_inventory_ownership,
    check_secret_disclosure,
    check_vital_state,
    check_world_actions,
)


class ContradictionVerifier:
    """Runs all six deterministic rules in precedence order without mutating the graph."""

    def verify(
        self,
        world: TemporalWorldGraph,
        request: VerificationRequest,
    ) -> VerificationResult:
        """Verify structured NPC claims and proposed actions against ``world``."""
        all_violations: list[Violation] = []
        claim_evaluations: list[ClaimEvaluation] = []
        action_evaluations: list[ActionEvaluation] = []

        # Validate the speaking NPC exists before running rules.
        if (
            not world.has_node(request.npc_id)
            or world.graph.nodes[request.npc_id].get("node_type") != "character"
        ):
            all_violations.append(
                Violation(
                    violation_id="viol_001_nonexistent_entity_violation",
                    rule_code="NONEXISTENT_ENTITY_VIOLATION",
                    npc_id=request.npc_id,
                    offending_claim=f"npc_id='{request.npc_id}'",
                    expected_world_state=f"Existing character node '{request.npc_id}'",
                    explanation=f"Speaking NPC '{request.npc_id}' does not exist in Layer 1.",
                    game_time=request.game_time,
                    severity="critical",
                )
            )
            return VerificationResult(
                is_valid=False,
                overall_status="invalid_contradiction",
                npc_id=request.npc_id,
                game_time=request.game_time,
                violations=all_violations,
                fallback_response=generate_safe_fallback(
                    world, request.npc_id, all_violations, request.game_time
                ),
            )

        # Validate the speaking NPC is alive at request.game_time.
        if world.get_character_status_at(request.npc_id, request.game_time) == "dead":
            death_time = world.graph.nodes[request.npc_id].get("death_time")
            all_violations.append(
                Violation(
                    violation_id="pending",
                    rule_code="VITAL_STATE_VIOLATION",
                    npc_id=request.npc_id,
                    offending_claim=f"npc_id='{request.npc_id}' speaking at {request.game_time}",
                    expected_world_state=(
                        f"status('{request.npc_id}', {request.game_time}) == 'dead' (cannot speak)"
                    ),
                    explanation=(
                        f"Dead character '{request.npc_id}' (died at {death_time}) "
                        f"cannot speak or participate in interrogation at {request.game_time}."
                    ),
                    game_time=request.game_time,
                    severity="critical",
                )
            )

        # Execute all 6 rules in documented precedence order (no short-circuiting).
        rule_runners = (
            check_entity_existence,
            check_secret_disclosure,
            check_vital_state,
            check_alibi_and_timeline,
            check_inventory_ownership,
        )
        for runner in rule_runners:
            viols, evals = runner(world, request.npc_id, request.game_time, request.claims)
            all_violations.extend(viols)
            claim_evaluations.extend(evals)

        action_viols, action_evals = check_world_actions(
            world, request.npc_id, request.game_time, request.proposed_actions
        )
        all_violations.extend(action_viols)
        action_evaluations.extend(action_evals)

        # Deterministic ordering and sequential violation IDs.
        all_violations.sort(
            key=lambda v: (
                RULE_PRECEDENCE[v.rule_code],
                v.offending_claim,
                v.explanation,
            )
        )
        numbered_violations = [
            viol.model_copy(
                update={"violation_id": f"viol_{idx:03d}_{viol.rule_code.lower()}"}
            )
            for idx, viol in enumerate(all_violations, start=1)
        ]

        is_valid = len(numbered_violations) == 0
        overall_status = self._determine_overall_status(
            is_valid=is_valid,
            violations=numbered_violations,
            claim_evaluations=claim_evaluations,
        )

        # Only approve actions when the entire verification result is valid.
        approved_actions = list(request.proposed_actions) if is_valid else []
        fallback_response = (
            None
            if is_valid
            else generate_safe_fallback(
                world, request.npc_id, numbered_violations, request.game_time
            )
        )

        return VerificationResult(
            is_valid=is_valid,
            overall_status=overall_status,
            npc_id=request.npc_id,
            game_time=request.game_time,
            claim_evaluations=claim_evaluations,
            action_evaluations=action_evaluations,
            violations=numbered_violations,
            approved_actions=approved_actions,
            fallback_response=fallback_response,
        )

    @staticmethod
    def _determine_overall_status(
        is_valid: bool,
        violations: list[Violation],
        claim_evaluations: list[ClaimEvaluation],
    ) -> VerificationStatus:
        if not is_valid:
            primary = violations[0].rule_code
            if primary == "UNAUTHORIZED_SECRET_DISCLOSURE":
                return "unauthorized_secret_disclosure"
            if primary == "INVALID_WORLD_ACTION":
                return "invalid_action"
            return "invalid_contradiction"

        statuses = {ev.status for ev in claim_evaluations}
        if "valid_authorized_deception" in statuses:
            return "valid_authorized_deception"
        if "valid_npc_belief" in statuses:
            return "valid_npc_belief"
        return "valid_truth"
