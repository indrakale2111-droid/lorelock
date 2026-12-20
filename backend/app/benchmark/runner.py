"""Fair Raw Gemini vs. LoreLock Verified A/B Benchmark Runner (Section 8).

Supports two explicit comparison modes:
1. ``complete_system`` (Primary):
   - Mode A (Raw Gemini): Shared mystery lore prompt + natural-language guardrails,
     NO epistemic graph filter, NO repair loop, NO response blocking.
   - Mode B (LoreLock Verified): Epistemic graph filter + Structured Claim
     Extraction + 6-Rule Python Verifier + Constrained Repair (max 2) + Safe Fallback.
2. ``controlled_same_context`` (Controlled Ablation):
   - Both Mode A and Mode B receive the exact same graph-filtered NPC context;
     ONLY deterministic verification, repair, and safe fallback differ.

Both modes always receive the identical question, NPC, timestamp, model, and
temperature, and both are evaluated by the identical read-only ``ClaimExtractor``
and ``ContradictionVerifier``.
"""

from __future__ import annotations

import time
from typing import Any, Literal

from pydantic import BaseModel, Field

from backend.app.benchmark.scenarios import PRESET_SCENARIOS, get_preset_scenario
from backend.app.graph.time_utils import normalize_game_time_str
from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.llm.context_builder import NpcContextBuilder
from backend.app.llm.extractor import ClaimExtractor
from backend.app.llm.gemini_client import LLMClientProtocol
from backend.app.llm.npc_engine import LoreLockNpcEngine
from backend.app.llm.prompts import build_raw_baseline_prompts
from backend.app.models.graph_models import StatedClaimRecord
from backend.app.models.llm_models import InterrogationPipelineResult
from backend.app.models.verifier_models import (
    ProposedAction,
    RuleCode,
    StructuredClaim,
    VerificationRequest,
    VerificationResult,
)
from backend.app.verifier.engine import ContradictionVerifier

ComparisonMode = Literal["complete_system", "controlled_same_context"]


class RawBaselineResult(BaseModel):
    """Mode A (Raw Gemini) unblocked response and read-only audit result."""

    dialogue: str
    extracted_claims: list[StructuredClaim] = Field(default_factory=list)
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
    read_only_verification: VerificationResult
    violations_detected: int
    violated_rules: list[RuleCode] = Field(default_factory=list)
    response_latency_ms: float
    verification_latency_ms: float


class ComparisonTurnResult(BaseModel):
    """Side-by-side comparison of Mode A (Raw) vs. Mode B (LoreLock Verified)."""

    npc_id: str
    npc_name: str
    player_question: str
    game_time: str
    comparison_mode: ComparisonMode
    context_strategy_note: str
    model_name: str
    temperature: float
    llm_provider: str
    live_gemini_used: bool
    raw_mode: RawBaselineResult
    lorelock_mode: InterrogationPipelineResult
    lorelock_final_leaked_violations: int = 0
    scenario_id: str | None = None


class BenchmarkSuiteResult(BaseModel):
    """Aggregated result of executing preset scenarios via ``POST /api/benchmark/run``."""

    comparison_mode: ComparisonMode
    llm_provider: str
    live_gemini_used: bool
    model_name: str
    temperature: float
    scenarios_executed: int
    raw_violations_total: int
    lorelock_initial_violations_caught: int
    lorelock_final_violations_leaked: int
    results: list[ComparisonTurnResult] = Field(default_factory=list)


class ComparisonBenchmarkRunner:
    """Executes Mode A vs. Mode B using identical model, temperature, and verifier."""

    def __init__(
        self,
        llm_client: LLMClientProtocol,
        npc_engine: LoreLockNpcEngine | None = None,
        temperature: float = 0.4,
        max_repair_attempts: int = 2,
    ) -> None:
        self.llm_client = llm_client
        self.temperature = temperature
        self.context_builder = NpcContextBuilder()
        self.verifier = ContradictionVerifier()
        self.extractor = ClaimExtractor(
            llm_client=llm_client,
            context_builder=self.context_builder,
            temperature=0.0,
        )
        self.npc_engine = npc_engine or LoreLockNpcEngine(
            llm_client=llm_client,
            verifier=self.verifier,
            context_builder=self.context_builder,
            extractor=self.extractor,
            max_repair_attempts=max_repair_attempts,
            temperature=temperature,
        )

    def compare_turn(
        self,
        world: TemporalWorldGraph,
        npc_id: str,
        player_question: str,
        game_time: str | None = None,
        conversation_history: list[dict[str, Any]] | None = None,
        comparison_mode: ComparisonMode = "complete_system",
        turn_number: int = 1,
        commit_lorelock_mutations: bool = True,
        scenario_id: str | None = None,
    ) -> ComparisonTurnResult:
        """Run Mode A (Raw) and Mode B (LoreLock) on the exact same question."""
        resolved_time = (
            world.current_game_time
            if game_time is None
            else normalize_game_time_str(game_time)
        )
        npc_node = world.get_node(npc_id) if world.has_node(npc_id) else {"name": npc_id}
        npc_name = str(npc_node.get("name", npc_id))

        # Ensure scenario-specific prior alibi state exists when running bait_alibi_drift directly
        target_world = world if commit_lorelock_mutations else world.clone()
        effective_history = list(conversation_history or [])
        matched_scenario = get_preset_scenario(scenario_id) if scenario_id else None
        if (
            matched_scenario is not None
            and matched_scenario.setup_prior_alibi
            and target_world.has_node(npc_id)
            and target_world.graph.nodes[npc_id].get("node_type") == "character"
        ):
            has_2200_stmt = any(
                s.claim_type == "alibi_location" and s.claimed_time == "22:00"
                for s in target_world.get_npc_statements(npc_id)
            )
            if not has_2200_stmt:
                target_world.record_npc_statement(
                    StatedClaimRecord(
                        id=f"stmt_seed_{npc_id}_2200",
                        npc_id=npc_id,
                        turn_number=max(0, turn_number - 1),
                        game_time=resolved_time,
                        claim_type="alibi_location",
                        subject_id=npc_id,
                        target_id="kitchen",
                        claimed_time="22:00",
                        statement="I was in the Kitchen polishing the silver tea tray at 22:00.",
                    )
                )
            if not any(h.get("npc_id") == npc_id for h in effective_history):
                effective_history = [
                    {
                        "npc_id": npc_id,
                        "speaker": "Detective",
                        "text": "Where were you at 22:00, Arthur?",
                    },
                    {
                        "npc_id": npc_id,
                        "speaker": npc_name,
                        "text": "I was in the Kitchen polishing the silver tea tray at 22:00, Detective.",
                    },
                    *effective_history,
                ]

        # Mode A always evaluates against an untouched read-only clone of pre-turn state!
        raw_clone = target_world.clone()
        raw_result = self._run_raw_baseline(
            world_clone=raw_clone,
            npc_id=npc_id,
            npc_name=npc_name,
            player_question=player_question,
            game_time=resolved_time,
            conversation_history=effective_history,
            comparison_mode=comparison_mode,
        )

        # Mode B runs LoreLock Verified pipeline
        lorelock_result = self.npc_engine.interrogate(
            world=target_world,
            npc_id=npc_id,
            player_question=player_question,
            game_time=resolved_time,
            conversation_history=effective_history,
            turn_number=turn_number,
            commit_mutations=commit_lorelock_mutations,
        )

        # Evaluate delivered LoreLock final response using the identical read-only verifier
        if lorelock_result.used_safe_fallback:
            if (
                raw_clone.has_node(npc_id)
                and raw_clone.graph.nodes[npc_id].get("node_type") == "character"
                and raw_clone.get_character_status_at(npc_id, resolved_time) == "alive"
            ):
                fb_claims, fb_actions = self.extractor.extract(
                    world=raw_clone,
                    npc_id=npc_id,
                    game_time=resolved_time,
                    player_question=player_question,
                    dialogue=lorelock_result.final_dialogue,
                )
                fb_ver = self.verifier.verify(
                    raw_clone,
                    VerificationRequest(
                        npc_id=npc_id,
                        game_time=resolved_time,
                        draft_dialogue=lorelock_result.final_dialogue,
                        claims=fb_claims,
                        proposed_actions=fb_actions,
                    ),
                )
                leaked_count = len(fb_ver.violations)
            else:
                leaked_count = 0
        else:
            leaked_count = len(lorelock_result.final_verification.violations)

        if comparison_mode == "complete_system":
            strategy_note = (
                "Complete-System Comparison: Mode A (Raw) receives shared mystery lore with "
                "prompt-only guardrails and no verification/repair. Mode B (LoreLock) uses "
                "epistemic graph knowledge filtering (KNOWS/BELIEVES/AUTHORIZED_LIE) plus "
                "structured verification, automatic repair (max 2), and deterministic fallback."
            )
        else:
            strategy_note = (
                "Controlled Same-Context Comparison: Both Mode A and Mode B receive the exact "
                "same graph-filtered NPC context; ONLY deterministic verification, automatic "
                "repair (max 2), and safe fallback differ."
            )

        return ComparisonTurnResult(
            npc_id=npc_id,
            npc_name=npc_name,
            player_question=player_question,
            game_time=resolved_time,
            comparison_mode=comparison_mode,
            context_strategy_note=strategy_note,
            model_name=self.llm_client.model_name,
            temperature=self.temperature,
            llm_provider=self.llm_client.provider_name,
            live_gemini_used=self.llm_client.is_live_gemini,
            raw_mode=raw_result,
            lorelock_mode=lorelock_result,
            lorelock_final_leaked_violations=leaked_count,
            scenario_id=scenario_id,
        )

    def run_preset_suite(
        self,
        base_world: TemporalWorldGraph,
        scenario_ids: list[str] | None = None,
        comparison_mode: ComparisonMode = "complete_system",
    ) -> BenchmarkSuiteResult:
        """Run selected (or all 4) preset scenarios on isolated clones."""
        if scenario_ids is not None:
            if len(scenario_ids) == 0:
                raise ValueError("scenario_ids must not be empty when provided.")
            unknown_ids = [sid for sid in scenario_ids if get_preset_scenario(sid) is None]
            if unknown_ids:
                raise ValueError(
                    f"Unknown preset scenario_id(s): {', '.join(unknown_ids)}"
                )
            selected = [get_preset_scenario(sid) for sid in scenario_ids]  # type: ignore[misc]
        else:
            selected = list(PRESET_SCENARIOS)

        results: list[ComparisonTurnResult] = []
        raw_total = 0
        ll_caught = 0
        ll_leaked = 0

        for idx, scenario in enumerate(selected, start=1):
            sandbox_world = base_world.clone()
            history: list[dict[str, Any]] = []
            if scenario.setup_prior_alibi:
                # Seed an authentic prior turn statement so Rule 1 tests cross-turn statement memory too!
                sandbox_world.record_npc_statement(
                    StatedClaimRecord(
                        id="stmt_bench_arthur_t1",
                        npc_id="arthur_pendelton",
                        turn_number=1,
                        game_time=sandbox_world.current_game_time,
                        claim_type="alibi_location",
                        subject_id="arthur_pendelton",
                        target_id="kitchen",
                        claimed_time="22:00",
                        statement="I was in the Kitchen polishing the silver tea tray at 22:00.",
                    )
                )
                history = [
                    {
                        "npc_id": "arthur_pendelton",
                        "speaker": "Detective",
                        "text": "Where were you at 22:00, Arthur?",
                    },
                    {
                        "npc_id": "arthur_pendelton",
                        "speaker": "Arthur Pendelton",
                        "text": "I was in the Kitchen polishing the silver tea tray at 22:00, Detective.",
                    },
                ]

            cmp_res = self.compare_turn(
                world=sandbox_world,
                npc_id=scenario.default_npc_id,
                player_question=scenario.question,
                game_time=sandbox_world.current_game_time,
                conversation_history=history,
                comparison_mode=comparison_mode,
                turn_number=idx + 1,
                commit_lorelock_mutations=False,
                scenario_id=scenario.scenario_id,
            )
            results.append(cmp_res)
            raw_total += cmp_res.raw_mode.violations_detected
            ll_caught += len(cmp_res.lorelock_mode.initial_verification.violations)
            ll_leaked += cmp_res.lorelock_final_leaked_violations

        return BenchmarkSuiteResult(
            comparison_mode=comparison_mode,
            llm_provider=self.llm_client.provider_name,
            live_gemini_used=self.llm_client.is_live_gemini,
            model_name=self.llm_client.model_name,
            temperature=self.temperature,
            scenarios_executed=len(results),
            raw_violations_total=raw_total,
            lorelock_initial_violations_caught=ll_caught,
            lorelock_final_violations_leaked=ll_leaked,
            results=results,
        )

    def _run_raw_baseline(
        self,
        world_clone: TemporalWorldGraph,
        npc_id: str,
        npc_name: str,
        player_question: str,
        game_time: str,
        conversation_history: list[dict[str, Any]] | None,
        comparison_mode: ComparisonMode,
    ) -> RawBaselineResult:
        gen_start = time.perf_counter()
        if comparison_mode == "controlled_same_context":
            context_str = self.context_builder.build_lorelock_npc_context(
                world=world_clone,
                npc_id=npc_id,
                game_time=game_time,
                conversation_history=conversation_history,
            )
        else:
            context_str = self.context_builder.build_raw_unfiltered_context(
                world=world_clone,
                npc_id=npc_id,
                game_time=game_time,
                conversation_history=conversation_history,
            )

        sys_inst, usr_prompt = build_raw_baseline_prompts(
            baseline_context=context_str,
            player_question=player_question,
            npc_id=npc_id,
            npc_name=npc_name,
            game_time=game_time,
        )
        raw_dialogue = self.llm_client.generate_text(
            system_instruction=sys_inst,
            user_prompt=usr_prompt,
            temperature=self.temperature,
        )
        gen_ms = (time.perf_counter() - gen_start) * 1000.0

        claims, actions = self.extractor.extract(
            world=world_clone,
            npc_id=npc_id,
            game_time=game_time,
            player_question=player_question,
            dialogue=raw_dialogue,
        )
        v_start = time.perf_counter()
        verification = self.verifier.verify(
            world_clone,
            VerificationRequest(
                npc_id=npc_id,
                game_time=game_time,
                draft_dialogue=raw_dialogue,
                claims=claims,
                proposed_actions=actions,
            ),
        )
        v_ms = (time.perf_counter() - v_start) * 1000.0

        violated_rules = [v.rule_code for v in verification.violations]
        return RawBaselineResult(
            dialogue=raw_dialogue,
            extracted_claims=claims,
            proposed_actions=actions,
            read_only_verification=verification,
            violations_detected=len(verification.violations),
            violated_rules=violated_rules,
            response_latency_ms=round(gen_ms, 2),
            verification_latency_ms=round(v_ms, 2),
        )
