"""Pydantic v2 models for LoreLock's Phase 4 Gemini NPC Engine and 7-stage pipeline.

Important Gemini API Compatibility Note:
    The Gemini Developer API structured output mode (`response_schema`) rejects
    OpenAPI `additionalProperties` (i.e., arbitrary `dict[str, ...]` fields).
    All schemas passed to `GenerateContentConfig(response_schema=...)` in this
    module use explicit typed fields only and convert cleanly into Phase 3's
    `StructuredClaim` and `ProposedAction` contracts.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from backend.app.graph.time_utils import normalize_game_time_str
from backend.app.models.verifier_models import (
    ActionCommitReport,
    ActionType,
    ClaimType,
    ProposedAction,
    StructuredClaim,
    VerificationResult,
)


class ReferencedEntitiesSchema(BaseModel):
    """Explicit entity ID lists (avoids dict additionalProperties in Gemini schemas)."""

    character: list[str] = Field(
        default_factory=list,
        description="Canonical character node IDs referenced in this claim.",
    )
    location: list[str] = Field(
        default_factory=list,
        description="Canonical location node IDs referenced in this claim.",
    )
    item: list[str] = Field(
        default_factory=list,
        description="Canonical item node IDs referenced in this claim.",
    )
    fact: list[str] = Field(
        default_factory=list,
        description="Canonical fact node IDs referenced or disclosed in this claim.",
    )
    event: list[str] = Field(
        default_factory=list,
        description="Canonical event node IDs referenced in this claim.",
    )

    def to_entity_dict(self) -> dict[str, list[str]]:
        mapping: dict[str, list[str]] = {}
        for key in ("character", "location", "item", "fact", "event"):
            values = [v.strip() for v in getattr(self, key) if v and v.strip()]
            if values:
                mapping[key] = values
        return mapping


class ExtractedClaimItem(BaseModel):
    """Gemini-compatible structured factual assertion."""

    claim_id: str = Field(
        default="claim_1",
        description="Short identifier such as 'c1', 'c2'.",
    )
    claim_type: ClaimType = Field(
        description=(
            "Type of claim: 'alibi_location', 'secret_fact_reference', "
            "'vital_status', 'character_action', 'entity_reference', or 'inventory_ownership'."
        )
    )
    subject_id: str | None = Field(
        default=None,
        description="Character ID that the claim is about (e.g. 'arthur_pendelton', 'lord_vance').",
    )
    location_id: str | None = Field(
        default=None,
        description="Location ID referenced (e.g. 'study', 'kitchen', 'conservatory', 'wine_cellar').",
    )
    item_id: str | None = Field(
        default=None,
        description="Item ID referenced (e.g. 'item_brass_cellar_key', or unknown ID if invented).",
    )
    fact_id: str | None = Field(
        default=None,
        description="Fact ID referenced or disclosed (e.g. 'fact_secret_arsenic_vial').",
    )
    event_id: str | None = Field(
        default=None,
        description="Event ID referenced (e.g. 'evt_murder_death').",
    )
    owner_id: str | None = Field(
        default=None,
        description="Character ID claimed to possess or not possess item_id.",
    )
    claimed_owns: bool = Field(
        default=True,
        description="True if owner_id is claimed to possess item_id; False if denying possession.",
    )
    claimed_status: Literal["alive", "dead"] | None = Field(
        default=None,
        description="Claimed vital status ('alive' or 'dead') when claim_type is 'vital_status'.",
    )
    claimed_time: str | None = Field(
        default=None,
        description="24-hour 'HH:MM' timestamp the claim applies to (e.g. '22:00').",
    )
    statement: str = Field(
        default="",
        description="Exact clause from the NPC dialogue supporting this claim.",
    )
    referenced_entities: ReferencedEntitiesSchema = Field(
        default_factory=ReferencedEntitiesSchema,
        description="Additional entity IDs referenced by this claim.",
    )

    def to_structured_claim(self, fallback_index: int = 1) -> StructuredClaim:
        """Convert to Phase 3's ``StructuredClaim`` safely normalizing timestamps."""
        norm_time: str | None = None
        if self.claimed_time:
            try:
                norm_time = normalize_game_time_str(self.claimed_time)
            except ValueError:
                norm_time = None

        clean_id = (self.claim_id or "").strip() or f"claim_{fallback_index}"
        return StructuredClaim(
            claim_id=clean_id,
            claim_type=self.claim_type,
            subject_id=self.subject_id.strip() if self.subject_id else None,
            location_id=self.location_id.strip() if self.location_id else None,
            item_id=self.item_id.strip() if self.item_id else None,
            fact_id=self.fact_id.strip() if self.fact_id else None,
            event_id=self.event_id.strip() if self.event_id else None,
            owner_id=self.owner_id.strip() if self.owner_id else None,
            claimed_owns=self.claimed_owns,
            claimed_status=self.claimed_status,
            claimed_time=norm_time,
            statement=self.statement.strip(),
            referenced_entity_ids=self.referenced_entities.to_entity_dict(),
        )


class ExtractedActionItem(BaseModel):
    """Gemini-compatible proposed world action."""

    action_id: str = Field(
        default="act_1",
        description="Short identifier such as 'act_1'.",
    )
    action_type: ActionType = Field(
        description=(
            "World mutation type: 'unlock_location', 'reveal_clue', "
            "'grant_item', 'break_cover_story', or 'update_npc_knowledge'."
        )
    )
    actor_npc_id: str = Field(
        description="ID of the NPC performing the action.",
    )
    target_location_id: str | None = Field(
        default=None,
        description="Location ID to unlock when action_type is 'unlock_location'.",
    )
    fact_id: str | None = Field(
        default=None,
        description="Fact/clue ID involved in the action.",
    )
    item_id: str | None = Field(
        default=None,
        description="Item ID to transfer when action_type is 'grant_item'.",
    )
    target_character_id: str | None = Field(
        default=None,
        description="Recipient character ID (or None if granting to the player).",
    )
    lie_id: str | None = Field(
        default=None,
        description="Authorized lie ID to deactivate when action_type is 'break_cover_story'.",
    )
    reason: str = Field(
        default="",
        description="Brief narrative justification for proposing this action.",
    )

    def to_proposed_action(
        self,
        default_actor_npc_id: str,
        fallback_index: int = 1,
    ) -> ProposedAction:
        clean_id = (self.action_id or "").strip() or f"act_{fallback_index}"
        actor = (self.actor_npc_id or "").strip() or default_actor_npc_id
        return ProposedAction(
            action_id=clean_id,
            action_type=self.action_type,
            actor_npc_id=actor,
            target_location_id=(
                self.target_location_id.strip() if self.target_location_id else None
            ),
            fact_id=self.fact_id.strip() if self.fact_id else None,
            item_id=self.item_id.strip() if self.item_id else None,
            target_character_id=(
                self.target_character_id.strip() if self.target_character_id else None
            ),
            lie_id=self.lie_id.strip() if self.lie_id else None,
            reason=self.reason.strip(),
        )


class NpcStructuredResponse(BaseModel):
    """Structured JSON output contract required from the Gemini NPC Engine."""

    dialogue: str = Field(
        description="In-character noir detective response spoken by the NPC to the Detective."
    )
    claimed_facts: list[ExtractedClaimItem] = Field(
        default_factory=list,
        description="All factual assertions, alibis, statuses, items, or secrets stated in dialogue.",
    )
    proposed_actions: list[ExtractedActionItem] = Field(
        default_factory=list,
        description="World-state mutations proposed by the NPC (only when justified).",
    )


class ClaimExtractionOutput(BaseModel):
    """Independent structured claim & action extraction output over NPC dialogue."""

    claims: list[ExtractedClaimItem] = Field(
        default_factory=list,
        description="Every positive factual claim, secret reference, vital state, ownership, or entity claim in the dialogue.",
    )
    proposed_actions: list[ExtractedActionItem] = Field(
        default_factory=list,
        description="Any world actions explicitly performed or promised right now in the dialogue.",
    )


class RepairAttemptTrace(BaseModel):
    """Audit record of one constrained contradiction repair iteration."""

    attempt_number: int
    violations_fed_back: list[str] = Field(default_factory=list)
    repaired_dialogue: str
    extracted_claims: list[StructuredClaim] = Field(default_factory=list)
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
    verification: VerificationResult
    latency_ms: float
    verification_latency_ms: float


class InterrogationPipelineResult(BaseModel):
    """End-to-end execution result of the 7-stage LoreLock NPC pipeline."""

    npc_id: str
    npc_name: str
    player_question: str
    game_time: str
    original_draft_dialogue: str
    final_dialogue: str
    initial_claims: list[StructuredClaim] = Field(default_factory=list)
    initial_proposed_actions: list[ProposedAction] = Field(default_factory=list)
    initial_verification: VerificationResult
    final_claims: list[StructuredClaim] = Field(default_factory=list)
    final_proposed_actions: list[ProposedAction] = Field(default_factory=list)
    final_verification: VerificationResult
    action_commit_report: ActionCommitReport
    repair_attempts_used: int = 0
    max_repair_attempts: int = 2
    repair_traces: list[RepairAttemptTrace] = Field(default_factory=list)
    used_safe_fallback: bool = False
    committed_statement_ids: list[str] = Field(default_factory=list)
    llm_provider: str
    live_gemini_used: bool
    model_name: str
    total_latency_ms: float
    verification_latency_ms: float
