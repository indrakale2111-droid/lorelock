"""Action Mutation Gate ensuring only verified, atomic action batches mutate NetworkX.

Safety guarantees:
- Failed verification results are rejected immediately (0 mutations).
- Entire action batches are validated & dry-run on a deep clone first.
- If ANY single action fails validation, the real graph stays 100% untouched.
"""

from __future__ import annotations

from backend.app.graph.time_utils import parse_game_time
from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.models.verifier_models import (
    ActionCommitReport,
    ProposedAction,
    VerificationResult,
)
from backend.app.verifier.rules import check_world_actions


class ActionMutationGate:
    """Atomic commit gate between ``ContradictionVerifier`` and ``TemporalWorldGraph``."""

    def commit_verified_actions(
        self,
        world: TemporalWorldGraph,
        verification_result: VerificationResult,
    ) -> ActionCommitReport:
        """Validate the whole approved action batch on a clone before mutating ``world``."""
        if not verification_result.is_valid:
            return ActionCommitReport(
                committed=False,
                applied_action_ids=[],
                rejected_reason=(
                    f"Verification failed with status '{verification_result.overall_status}'. "
                    "Authoritative graph remains unchanged."
                ),
            )

        actions = verification_result.approved_actions
        if not actions:
            return ActionCommitReport(committed=True, applied_action_ids=[])

        # Stage 1: Validate the entire action batch against the pre-commit world state first.
        batch_violations, _ = check_world_actions(
            world,
            verification_result.npc_id,
            verification_result.game_time,
            actions,
        )
        if batch_violations:
            return ActionCommitReport(
                committed=False,
                applied_action_ids=[],
                rejected_reason=(
                    f"Action batch failed pre-commit validation: "
                    f"{batch_violations[0].explanation}"
                ),
            )

        # Stage 2: Atomic dry-run on an isolated deep clone.
        dry_run = world.clone()
        try:
            for action in actions:
                self._apply_single_action(dry_run, action, verification_result.game_time)
        except Exception as exc:
            return ActionCommitReport(
                committed=False,
                applied_action_ids=[],
                rejected_reason=f"Atomic dry-run aborted: {exc}",
            )

        # Stage 3: Both pre-commit validation and dry-run succeeded — commit to real graph.
        applied_ids: list[str] = []
        for action in actions:
            self._apply_single_action(world, action, verification_result.game_time)
            applied_ids.append(action.action_id)

        return ActionCommitReport(committed=True, applied_action_ids=applied_ids)

    @staticmethod
    def _apply_single_action(
        target_world: TemporalWorldGraph,
        action: ProposedAction,
        game_time: str,
    ) -> None:
        if action.action_type == "unlock_location":
            assert action.target_location_id is not None
            target_world.unlock_location(action.target_location_id)

        elif action.action_type == "reveal_clue":
            assert action.fact_id is not None
            target_world.mark_fact_discovered_by_player(action.fact_id)

        elif action.action_type == "grant_item":
            assert action.item_id is not None
            query_min = parse_game_time(game_time)
            # Close actor's ongoing POSSESSES edge at game_time (or remove if zero-width).
            for _, item_id, key, data in list(
                target_world.graph.out_edges(action.actor_npc_id, keys=True, data=True)
            ):
                if data.get("edge_type") == "POSSESSES" and item_id == action.item_id:
                    t_end = data.get("t_end")
                    if t_end is None or parse_game_time(t_end) > query_min:
                        if parse_game_time(data["t_start"]) == query_min:
                            target_world.graph.remove_edge(
                                action.actor_npc_id, item_id, key=key
                            )
                        else:
                            target_world.graph[action.actor_npc_id][item_id][key][
                                "t_end"
                            ] = game_time

            if action.target_character_id is not None:
                target_world.graph.nodes[action.item_id]["held_by_player"] = False
                target_world.record_item_ownership(
                    action.target_character_id, action.item_id, game_time, None
                )
            else:
                target_world.graph.nodes[action.item_id]["held_by_player"] = True

        elif action.action_type == "break_cover_story":
            assert action.lie_id is not None
            target_world.deactivate_authorized_lie(action.actor_npc_id, action.lie_id)

        elif action.action_type == "update_npc_knowledge":
            assert action.fact_id is not None
            target_id = action.target_character_id or action.actor_npc_id
            target_world.record_npc_knowledge(
                npc_id=target_id,
                fact_id=action.fact_id,
                since_t=game_time,
                source="disclosed_by_player",
            )
