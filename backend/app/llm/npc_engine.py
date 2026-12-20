"""LoreLock 7-Stage Neuro-Symbolic NPC Interrogation Engine (Phase 4).

Pipeline:
    1. Epistemic Context Projection (`TemporalWorldGraph.get_npc_visible_world`)
    2. Gemini Structured Draft (`NpcStructuredResponse`)
    3. Independent Claim & Action Extraction (`ClaimExtractor`)
    4. Deterministic Python Verification (`ContradictionVerifier` — 6 Rules)
    5. Violation Feedback Packaging (if invalid & `attempts < max_repair_attempts`)
    6. Constrained Gemini Repair + Re-Extraction + Re-Verification (max 2 retries)
    7. Atomic Action Mutation Gate Commit OR Deterministic Safe Fallback (0 mutations)
"""

from __future__ import annotations

import time
from typing import Any

from backend.app.graph.time_utils import normalize_game_time_str
from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.llm.context_builder import NpcContextBuilder
from backend.app.llm.extractor import ClaimExtractor
from backend.app.llm.gemini_client import LLMClientError, LLMClientProtocol
from backend.app.llm.prompts import build_lorelock_draft_prompts, build_repair_prompts
from backend.app.models.graph_models import StatedClaimRecord
from backend.app.models.llm_models import (
    InterrogationPipelineResult,
    NpcStructuredResponse,
    RepairAttemptTrace,
)
from backend.app.models.verifier_models import (
    ActionCommitReport,
    ProposedAction,
    StructuredClaim,
    VerificationRequest,
)
from backend.app.verifier.action_gate import ActionMutationGate
from backend.app.verifier.engine import ContradictionVerifier
from backend.app.verifier.fallback import generate_safe_fallback


class LoreLockNpcEngine:
    """Executes verified, auto-repairing NPC turns without ever leaking or corrupting state."""

    def __init__(
        self,
        llm_client: LLMClientProtocol,
        verifier: ContradictionVerifier | None = None,
        action_gate: ActionMutationGate | None = None,
        context_builder: NpcContextBuilder | None = None,
        extractor: ClaimExtractor | None = None,
        max_repair_attempts: int = 2,
        temperature: float = 0.4,
    ) -> None:
        if max_repair_attempts < 0:
            raise ValueError("max_repair_attempts must be >= 0.")
        self.llm_client = llm_client
        self.verifier = verifier or ContradictionVerifier()
        self.action_gate = action_gate or ActionMutationGate()
        self.context_builder = context_builder or NpcContextBuilder()
        self.extractor = extractor or ClaimExtractor(
            llm_client=llm_client,
            context_builder=self.context_builder,
            temperature=0.0,
        )
        self.max_repair_attempts = max_repair_attempts
        self.temperature = temperature

    def interrogate(
        self,
        world: TemporalWorldGraph,
        npc_id: str,
        player_question: str,
        game_time: str | None = None,
        conversation_history: list[dict[str, Any]] | None = None,
        turn_number: int = 1,
        commit_mutations: bool = True,
    ) -> InterrogationPipelineResult:
        """Run one complete LoreLock NPC turn through the 7-stage firewall."""
        turn_start = time.perf_counter()
        resolved_time = (
            world.current_game_time
            if game_time is None
            else normalize_game_time_str(game_time)
        )

        # Guard: Nonexistent, non-character, or deceased NPC fails closed immediately via verifier
        if (
            not world.has_node(npc_id)
            or world.graph.nodes[npc_id].get("node_type") != "character"
            or world.get_character_status_at(npc_id, resolved_time) == "dead"
        ):
            npc_display_name = (
                str(world.graph.nodes[npc_id].get("name", npc_id))
                if world.has_node(npc_id)
                else npc_id
            )
            v_start = time.perf_counter()
            invalid_res = self.verifier.verify(
                world,
                VerificationRequest(
                    npc_id=npc_id,
                    game_time=resolved_time,
                    draft_dialogue="",
                ),
            )
            v_ms = (time.perf_counter() - v_start) * 1000.0
            fallback_text = invalid_res.fallback_response or generate_safe_fallback(
                world, npc_id, invalid_res.violations, resolved_time
            )
            gate_report = self.action_gate.commit_verified_actions(world, invalid_res)
            total_ms = (time.perf_counter() - turn_start) * 1000.0
            return InterrogationPipelineResult(
                npc_id=npc_id,
                npc_name=npc_display_name,
                player_question=player_question,
                game_time=resolved_time,
                original_draft_dialogue="",
                final_dialogue=fallback_text,
                initial_verification=invalid_res,
                final_verification=invalid_res,
                action_commit_report=gate_report,
                repair_attempts_used=0,
                max_repair_attempts=self.max_repair_attempts,
                used_safe_fallback=True,
                llm_provider=self.llm_client.provider_name,
                live_gemini_used=self.llm_client.is_live_gemini,
                model_name=self.llm_client.model_name,
                total_latency_ms=round(total_ms, 2),
                verification_latency_ms=round(v_ms, 2),
            )

        npc_node = world.get_node(npc_id)
        npc_name = str(npc_node.get("name", npc_id))

        # Stage 1: Epistemic Context + Gemini Structured Draft
        npc_context = self.context_builder.build_lorelock_npc_context(
            world=world,
            npc_id=npc_id,
            game_time=resolved_time,
            conversation_history=conversation_history,
        )
        draft_sys, draft_user = build_lorelock_draft_prompts(
            npc_context=npc_context,
            player_question=player_question,
            npc_id=npc_id,
            game_time=resolved_time,
        )
        draft_resp = self.llm_client.generate_structured(
            system_instruction=draft_sys,
            user_prompt=draft_user,
            response_schema=NpcStructuredResponse,
            temperature=self.temperature,
        )

        # Stage 2: Structured Claim & Action Extraction
        initial_claims, initial_actions = self.extractor.extract(
            world=world,
            npc_id=npc_id,
            game_time=resolved_time,
            player_question=player_question,
            dialogue=draft_resp.dialogue,
            self_reported_claims=draft_resp.claimed_facts,
            self_reported_actions=draft_resp.proposed_actions,
        )

        # Stage 3: Deterministic Python Verification
        v_start = time.perf_counter()
        initial_verification = self.verifier.verify(
            world,
            VerificationRequest(
                npc_id=npc_id,
                game_time=resolved_time,
                draft_dialogue=draft_resp.dialogue,
                claims=initial_claims,
                proposed_actions=initial_actions,
            ),
        )
        total_verify_ms = (time.perf_counter() - v_start) * 1000.0

        current_dialogue = draft_resp.dialogue
        current_claims: list[StructuredClaim] = initial_claims
        current_actions: list[ProposedAction] = initial_actions
        current_verification = initial_verification
        repair_traces: list[RepairAttemptTrace] = []
        repair_attempts_used = 0

        # Stages 4–6: Constrained Repair & Re-Verification Loop (max 2 attempts)
        while (
            not current_verification.is_valid
            and repair_attempts_used < self.max_repair_attempts
        ):
            repair_attempts_used += 1
            attempt_start = time.perf_counter()
            violations_summary = [
                f"{v.rule_code}: {v.explanation}"
                for v in current_verification.violations
            ]
            rep_sys, rep_user = build_repair_prompts(
                npc_context=npc_context,
                player_question=player_question,
                npc_id=npc_id,
                game_time=resolved_time,
                failed_dialogue=current_dialogue,
                violations=current_verification.violations,
                attempt_number=repair_attempts_used,
            )

            try:
                repaired_resp = self.llm_client.generate_structured(
                    system_instruction=rep_sys,
                    user_prompt=rep_user,
                    response_schema=NpcStructuredResponse,
                    temperature=max(0.1, self.temperature - 0.15),
                )
                rep_claims, rep_actions = self.extractor.extract(
                    world=world,
                    npc_id=npc_id,
                    game_time=resolved_time,
                    player_question=player_question,
                    dialogue=repaired_resp.dialogue,
                    self_reported_claims=repaired_resp.claimed_facts,
                    self_reported_actions=repaired_resp.proposed_actions,
                )
                rep_dialogue = repaired_resp.dialogue
            except LLMClientError:
                # Keep current failed verification if repair call returns malformed JSON
                rep_dialogue = current_dialogue
                rep_claims = current_claims
                rep_actions = current_actions

            rv_start = time.perf_counter()
            rep_verification = self.verifier.verify(
                world,
                VerificationRequest(
                    npc_id=npc_id,
                    game_time=resolved_time,
                    draft_dialogue=rep_dialogue,
                    claims=rep_claims,
                    proposed_actions=rep_actions,
                ),
            )
            rv_ms = (time.perf_counter() - rv_start) * 1000.0
            total_verify_ms += rv_ms
            attempt_ms = (time.perf_counter() - attempt_start) * 1000.0

            repair_traces.append(
                RepairAttemptTrace(
                    attempt_number=repair_attempts_used,
                    violations_fed_back=violations_summary,
                    repaired_dialogue=rep_dialogue,
                    extracted_claims=rep_claims,
                    proposed_actions=rep_actions,
                    verification=rep_verification,
                    latency_ms=round(attempt_ms, 2),
                    verification_latency_ms=round(rv_ms, 2),
                )
            )

            current_dialogue = rep_dialogue
            current_claims = rep_claims
            current_actions = rep_actions
            current_verification = rep_verification

        # Stage 7: Action Mutation Gate OR Deterministic Safe Fallback
        used_safe_fallback = False
        committed_statement_ids: list[str] = []

        if current_verification.is_valid:
            if commit_mutations:
                commit_report = self.action_gate.commit_verified_actions(
                    world, current_verification
                )
                if not commit_report.committed:
                    used_safe_fallback = True
                    final_dialogue = generate_safe_fallback(
                        world, npc_id, current_verification.violations, resolved_time
                    )
                else:
                    final_dialogue = current_dialogue
                    committed_statement_ids = self._record_verified_statements(
                        world=world,
                        npc_id=npc_id,
                        game_time=resolved_time,
                        turn_number=turn_number,
                        claims=current_claims,
                        dialogue=final_dialogue,
                    )
            else:
                commit_report = ActionCommitReport(
                    committed=False,
                    applied_action_ids=[],
                    rejected_reason="Dry-run / read-only execution (commit_mutations=False).",
                )
                final_dialogue = current_dialogue
        else:
            commit_report = self.action_gate.commit_verified_actions(
                world, current_verification
            )
            used_safe_fallback = True
            final_dialogue = (
                current_verification.fallback_response
                or generate_safe_fallback(
                    world, npc_id, current_verification.violations, resolved_time
                )
            )

        total_ms = (time.perf_counter() - turn_start) * 1000.0
        return InterrogationPipelineResult(
            npc_id=npc_id,
            npc_name=npc_name,
            player_question=player_question,
            game_time=resolved_time,
            original_draft_dialogue=draft_resp.dialogue,
            final_dialogue=final_dialogue,
            initial_claims=initial_claims,
            initial_proposed_actions=initial_actions,
            initial_verification=initial_verification,
            final_claims=current_claims,
            final_proposed_actions=current_actions,
            final_verification=current_verification,
            action_commit_report=commit_report,
            repair_attempts_used=repair_attempts_used,
            max_repair_attempts=self.max_repair_attempts,
            repair_traces=repair_traces,
            used_safe_fallback=used_safe_fallback,
            committed_statement_ids=committed_statement_ids,
            llm_provider=self.llm_client.provider_name,
            live_gemini_used=self.llm_client.is_live_gemini,
            model_name=self.llm_client.model_name,
            total_latency_ms=round(total_ms, 2),
            verification_latency_ms=round(total_verify_ms, 2),
        )

    @staticmethod
    def _record_verified_statements(
        world: TemporalWorldGraph,
        npc_id: str,
        game_time: str,
        turn_number: int,
        claims: list[StructuredClaim],
        dialogue: str,
    ) -> list[str]:
        """Record verified location and ownership claims in Layer 3 STATED_CLAIM memory."""
        existing = world.get_npc_statements(npc_id)
        recorded_ids: list[str] = []

        for idx, claim in enumerate(claims, start=1):
            subject_id = claim.subject_id or npc_id
            if (
                claim.claim_type == "alibi_location"
                and subject_id
                and claim.location_id
                and world.has_node(subject_id)
            ):
                claimed_t = claim.claimed_time or game_time
                already_exists = any(
                    s.claim_type == "alibi_location"
                    and s.subject_id == subject_id
                    and s.target_id == claim.location_id
                    and s.claimed_time == claimed_t
                    for s in existing
                )
                if already_exists:
                    continue
                stmt_id = f"stmt_{npc_id}_t{turn_number}_{idx}"
                record = StatedClaimRecord(
                    id=stmt_id,
                    npc_id=npc_id,
                    turn_number=turn_number,
                    game_time=game_time,
                    claim_type="alibi_location",
                    subject_id=subject_id,
                    target_id=claim.location_id,
                    claimed_time=claimed_t,
                    statement=claim.statement or dialogue[:160],
                )
                world.record_npc_statement(record)
                existing.append(record)
                recorded_ids.append(stmt_id)

            elif claim.claim_type == "inventory_ownership" and claim.item_id:
                owner_id = claim.owner_id or claim.subject_id
                if not owner_id or not world.has_node(owner_id):
                    continue
                claimed_t = claim.claimed_time or game_time
                own_stmt_type = (
                    f"inventory_ownership:{'true' if claim.claimed_owns else 'false'}"
                )
                already_exists = any(
                    s.claim_type == own_stmt_type
                    and s.subject_id == owner_id
                    and s.target_id == claim.item_id
                    and s.claimed_time == claimed_t
                    for s in existing
                )
                if already_exists:
                    continue
                stmt_id = f"stmt_{npc_id}_t{turn_number}_{idx}"
                record = StatedClaimRecord(
                    id=stmt_id,
                    npc_id=npc_id,
                    turn_number=turn_number,
                    game_time=game_time,
                    claim_type=own_stmt_type,
                    subject_id=owner_id,
                    target_id=claim.item_id,
                    claimed_time=claimed_t,
                    statement=claim.statement or dialogue[:160],
                )
                world.record_npc_statement(record)
                existing.append(record)
                recorded_ids.append(stmt_id)
        return recorded_ids
