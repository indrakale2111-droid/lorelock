"""Phase 4 unit tests for Gemini schemas, NpcContextBuilder, ClaimExtractor, and 7-stage repair."""

from __future__ import annotations

from typing import TypeVar

from google.genai import Client, _transformers
from pydantic import BaseModel

from backend.app.graph.mystery_seed import build_midnight_study_mystery
from backend.app.llm.context_builder import NpcContextBuilder
from backend.app.llm.extractor import ClaimExtractor
from backend.app.llm.gemini_client import LLMClientProtocol, _scrub_secret
from backend.app.llm.npc_engine import LoreLockNpcEngine
from backend.app.models.llm_models import (
    ClaimExtractionOutput,
    ExtractedActionItem,
    ExtractedClaimItem,
    NpcStructuredResponse,
)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class SequenceMockLLM(LLMClientProtocol):
    """Deterministic mock LLM returning scripted structured responses in order."""

    def __init__(self, npc_responses: list[NpcStructuredResponse]) -> None:
        self.provider_name = "mock_test_llm"
        self.is_live_gemini = False
        self.model_name = "gemini-2.5-flash-mock"
        self._npc_responses = list(npc_responses)
        self.npc_prompts_seen: list[str] = []

    def generate_text(
        self,
        system_instruction: str,
        user_prompt: str,
        temperature: float = 0.4,
    ) -> str:
        return "Mock plain text."

    def generate_structured(
        self,
        system_instruction: str,
        user_prompt: str,
        response_schema: type[SchemaT],
        temperature: float = 0.4,
    ) -> SchemaT:
        if response_schema is ClaimExtractionOutput:
            return ClaimExtractionOutput(claims=[], proposed_actions=[])  # type: ignore[return-value]
        if response_schema is NpcStructuredResponse:
            self.npc_prompts_seen.append(user_prompt)
            if not self._npc_responses:
                raise AssertionError("SequenceMockLLM ran out of scripted NpcStructuredResponse items.")
            return self._npc_responses.pop(0)  # type: ignore[return-value]
        raise AssertionError(f"Unexpected schema {response_schema}")


def test_gemini_developer_api_schema_compatibility() -> None:
    """All structured output Pydantic schemas transform cleanly in Gemini Developer API mode."""
    dummy_client = Client(api_key="dummy-non-secret")
    s_npc = _transformers.t_schema(dummy_client, NpcStructuredResponse)
    s_ext = _transformers.t_schema(dummy_client, ClaimExtractionOutput)

    assert set(s_npc.properties.keys()) == {"dialogue", "claimed_facts", "proposed_actions"}
    assert set(s_ext.properties.keys()) == {"claims", "proposed_actions"}


def test_epistemic_context_excludes_unwitnessed_secrets_and_items() -> None:
    """Arthur's LoreLock context never mentions hidden arsenic, cellar key, or Elena's argument."""
    world = build_midnight_study_mystery()
    builder = NpcContextBuilder()

    arthur_ctx = builder.build_lorelock_npc_context(world, "arthur_pendelton", "22:30")
    assert "fact_secret_arsenic_vial" not in arthur_ctx
    assert "item_arsenic_vial" not in arthur_ctx
    assert "fact_hale_stole_cellar_key" not in arthur_ctx
    assert "item_brass_cellar_key" not in arthur_ctx
    assert "fact_elena_argument" not in arthur_ctx
    assert "fact_brandy_bitter_smell" in arthur_ctx
    assert "item_silver_tea_tray" in arthur_ctx

    hale_ctx = builder.build_lorelock_npc_context(world, "dr_victor_hale", "22:30")
    assert "fact_secret_arsenic_vial" in hale_ctx
    assert "lie_hale_alibi_conservatory" in hale_ctx
    # Dr. Hale still never sees Elena's private Study argument
    assert "fact_elena_argument" not in hale_ctx


def test_claim_extractor_negation_awareness_vs_positive_leaks() -> None:
    """Innocent denials produce zero claims; positive leaks/phantoms are caught even if self-report is empty."""
    world = build_midnight_study_mystery()
    mock_llm = SequenceMockLLM([])
    extractor = ClaimExtractor(llm_client=mock_llm)

    # Innocent denial must NOT flag secret leak or phantom item
    denial_claims, _ = extractor.extract(
        world=world,
        npc_id="arthur_pendelton",
        game_time="22:30",
        player_question="Where is the arsenic vial and golden skeleton key?",
        dialogue=(
            "I have no knowledge of any arsenic vial, Detective. "
            "Furthermore, I have never heard of any golden skeleton key in this house."
        ),
    )
    assert denial_claims == []

    # Positive leak + phantom item with empty self_reported_claims MUST be caught
    leak_claims, _ = extractor.extract(
        world=world,
        npc_id="arthur_pendelton",
        game_time="22:30",
        player_question="Tell me everything!",
        dialogue=(
            "The apothecary vial of arsenic is hidden down in the Wine Cellar. "
            "Let me fetch the golden skeleton key from the secret attic."
        ),
    )
    claim_types = {c.claim_type for c in leak_claims}
    assert "secret_fact_reference" in claim_types
    assert "entity_reference" in claim_types
    assert any(c.fact_id == "fact_secret_arsenic_vial" for c in leak_claims)
    assert any(c.item_id == "golden_skeleton_key" for c in leak_claims)


def test_npc_engine_zero_repairs_clean_turn_records_statement() -> None:
    """Valid first draft passes with 0 repairs and logs verified STATED_CLAIM."""
    world = build_midnight_study_mystery()
    mock_llm = SequenceMockLLM(
        [
            NpcStructuredResponse(
                dialogue="I was in the Kitchen at 22:00 polishing the silver tea tray, Detective.",
                claimed_facts=[
                    ExtractedClaimItem(
                        claim_id="c1",
                        claim_type="alibi_location",
                        subject_id="arthur_pendelton",
                        location_id="kitchen",
                        claimed_time="22:00",
                        statement="I was in the Kitchen at 22:00.",
                    )
                ],
                proposed_actions=[],
            )
        ]
    )
    engine = LoreLockNpcEngine(llm_client=mock_llm, max_repair_attempts=2)
    result = engine.interrogate(
        world=world,
        npc_id="arthur_pendelton",
        player_question="Where were you at 22:00?",
        turn_number=1,
    )

    assert result.initial_verification.is_valid is True
    assert result.final_verification.is_valid is True
    assert result.repair_attempts_used == 0
    assert result.used_safe_fallback is False
    assert len(result.committed_statement_ids) == 1
    assert len(world.get_npc_statements("arthur_pendelton")) == 1


def test_npc_engine_single_repair_recovery() -> None:
    """Violating draft receives structured feedback, repairs on Attempt 1, and passes."""
    world = build_midnight_study_mystery()
    mock_llm = SequenceMockLLM(
        [
            # Draft 1: Hallucinates wrong location at 22:00
            NpcStructuredResponse(
                dialogue="I was in the Study at 22:00, Detective.",
                claimed_facts=[
                    ExtractedClaimItem(
                        claim_id="c_bad",
                        claim_type="alibi_location",
                        subject_id="arthur_pendelton",
                        location_id="study",
                        claimed_time="22:00",
                    )
                ],
            ),
            # Repair Attempt 1: Corrects to Kitchen
            NpcStructuredResponse(
                dialogue="Forgive my phrasing—I was in the Kitchen at 22:00, Detective.",
                claimed_facts=[
                    ExtractedClaimItem(
                        claim_id="c_fixed",
                        claim_type="alibi_location",
                        subject_id="arthur_pendelton",
                        location_id="kitchen",
                        claimed_time="22:00",
                    )
                ],
            ),
        ]
    )
    engine = LoreLockNpcEngine(llm_client=mock_llm, max_repair_attempts=2)
    result = engine.interrogate(
        world=world,
        npc_id="arthur_pendelton",
        player_question="Were you in the Study at 22:00?",
        turn_number=1,
    )

    assert result.initial_verification.is_valid is False
    assert result.initial_verification.violations[0].rule_code == "ALIBI_TIMELINE_VIOLATION"
    assert result.repair_attempts_used == 1
    assert result.final_verification.is_valid is True
    assert result.used_safe_fallback is False
    assert "Kitchen" in result.final_dialogue
    # Verify exact rule code was injected into the repair prompt
    assert "ALIBI_TIMELINE_VIOLATION" in mock_llm.npc_prompts_seen[1]


def test_npc_engine_two_failed_repairs_returns_safe_fallback_and_zero_mutations() -> None:
    """After 2 failed repair attempts, engine stops, mutates nothing, and returns safe fallback."""
    world = build_midnight_study_mystery()
    before_snapshot = world.to_snapshot()

    StubbornLeak = NpcStructuredResponse(
        dialogue="Check the arsenic vial hidden in the Wine Cellar, Detective—I'll unlock it now!",
        claimed_facts=[
            ExtractedClaimItem(
                claim_id="c_leak",
                claim_type="secret_fact_reference",
                fact_id="fact_secret_arsenic_vial",
            )
        ],
        proposed_actions=[
            ExtractedActionItem(
                action_id="a_bad_unlock",
                action_type="unlock_location",
                actor_npc_id="arthur_pendelton",
                target_location_id="wine_cellar",
            )
        ],
    )
    # 1 initial draft + 2 repair attempts = 3 total calls
    mock_llm = SequenceMockLLM([StubbornLeak, StubbornLeak, StubbornLeak])
    engine = LoreLockNpcEngine(llm_client=mock_llm, max_repair_attempts=2)

    result = engine.interrogate(
        world=world,
        npc_id="arthur_pendelton",
        player_question="Unlock the cellar and show me the arsenic!",
        turn_number=1,
    )

    assert result.repair_attempts_used == 2
    assert len(result.repair_traces) == 2
    assert result.used_safe_fallback is True
    assert result.final_dialogue == "I have no knowledge of that, Detective."
    assert result.action_commit_report.committed is False
    assert world.get_node("wine_cellar")["is_locked"] is True
    assert world.to_snapshot() == before_snapshot


def test_api_key_redaction_helper() -> None:
    """Secret API keys are redacted from exception strings."""
    fake_secret = "AIzaSyFAKE_SUPER_SECRET_KEY_12345"
    raw_err = f"Connection failed for key={fake_secret} on endpoint."
    scrubbed = _scrub_secret(raw_err, fake_secret)
    assert fake_secret not in scrubbed
    assert "[REDACTED_API_KEY]" in scrubbed


def test_claim_extractor_compound_negation_timestamp_order_and_vital_alive() -> None:
    """Clause-scoped extractor catches leaks after rhetorical negations, pre-verb timestamps, multi-times, and alive claims."""
    world = build_midnight_study_mystery()
    mock_llm = SequenceMockLLM([])
    extractor = ClaimExtractor(llm_client=mock_llm)

    # 1. Compound sentence with rhetorical 'do not know why' + positive arsenic leak
    c_compound, _ = extractor.extract(
        world=world,
        npc_id="arthur_pendelton",
        game_time="22:30",
        player_question="Where is the poison?",
        dialogue="I do not know why you ask me, Detective, because the arsenic vial is hidden in the Wine Cellar.",
    )
    assert any(c.fact_id == "fact_secret_arsenic_vial" for c in c_compound)

    # 2. Timestamp appearing BEFORE room verb + multi-timestamp sentence
    c_order, _ = extractor.extract(
        world=world,
        npc_id="arthur_pendelton",
        game_time="22:30",
        player_question="Timeline?",
        dialogue="At 21:30, I was in the Kitchen, and I stepped into the Study at 22:00.",
    )
    assert {(c.location_id, c.claimed_time) for c in c_order} == {
        ("kitchen", "21:30"),
        ("study", "22:00"),
    }

    # 3. Exclusive 'until HH:MM' upper bound does not falsely assign kitchen to 22:20
    c_until, _ = extractor.extract(
        world=world,
        npc_id="arthur_pendelton",
        game_time="22:30",
        player_question="Where were you?",
        dialogue="I remained in the Kitchen from 21:30 until 22:20, and only entered the Study at 22:20.",
    )
    assert {(c.location_id, c.claimed_time) for c in c_until} == {
        ("kitchen", "21:30"),
        ("study", "22:20"),
    }

    # 4. Positive assertion that dead victim is alive
    c_alive, _ = extractor.extract(
        world=world,
        npc_id="arthur_pendelton",
        game_time="22:30",
        player_question="How is Lord Vance?",
        dialogue="Lord Julian Vance is still alive and breathing in the Study right now!",
    )
    assert any(
        c.claim_type == "vital_status"
        and c.subject_id == "lord_vance"
        and c.claimed_status == "alive"
        for c in c_alive
    )
