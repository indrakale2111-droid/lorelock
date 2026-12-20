"""Pydantic v2 contracts for LoreLock's deterministic contradiction verifier.

These models define:
- Input claims and proposed world mutations (``StructuredClaim``, ``ProposedAction``, ``VerificationRequest``)
- Output evaluations, violations, and safe fallback (``Violation``, ``ClaimEvaluation``,
  ``ActionEvaluation``, ``VerificationResult``, ``ActionCommitReport``)
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from backend.app.graph.time_utils import normalize_game_time_str

VerificationStatus = Literal[
    "valid_truth",
    "valid_npc_belief",
    "valid_authorized_deception",
    "invalid_contradiction",
    "unauthorized_secret_disclosure",
    "invalid_action",
]

RuleCode = Literal[
    "NONEXISTENT_ENTITY_VIOLATION",
    "UNAUTHORIZED_SECRET_DISCLOSURE",
    "VITAL_STATE_VIOLATION",
    "ALIBI_TIMELINE_VIOLATION",
    "INVENTORY_OWNERSHIP_VIOLATION",
    "INVALID_WORLD_ACTION",
]

Severity = Literal["critical", "high", "medium"]

ClaimType = Literal[
    "alibi_location",
    "secret_fact_reference",
    "vital_status",
    "character_action",
    "entity_reference",
    "inventory_ownership",
]

ActionType = Literal[
    "unlock_location",
    "reveal_clue",
    "grant_item",
    "break_cover_story",
    "update_npc_knowledge",
]


# ---------------------------------------------------------------------------
# Input Contracts (Synthetic in Phase 3; extracted by Gemini in Phase 4)
# ---------------------------------------------------------------------------


class StructuredClaim(BaseModel):
    """One atomic structured assertion extracted from an NPC's draft dialogue."""

    claim_id: str
    claim_type: ClaimType
    subject_id: str | None = None
    location_id: str | None = None
    item_id: str | None = None
    fact_id: str | None = None
    event_id: str | None = None
    owner_id: str | None = None
    claimed_owns: bool = True
    claimed_status: Literal["alive", "dead"] | None = None
    claimed_time: str | None = None
    statement: str = ""
    referenced_entity_ids: dict[str, list[str]] = Field(default_factory=dict)

    @field_validator("claimed_time")
    @classmethod
    def _validate_claimed_time(cls, value: str | None) -> str | None:
        return None if value is None else normalize_game_time_str(value)


class ProposedAction(BaseModel):
    """A candidate world-state mutation that MUST pass the Action Mutation Gate."""

    action_id: str
    action_type: ActionType
    actor_npc_id: str
    target_location_id: str | None = None
    fact_id: str | None = None
    item_id: str | None = None
    target_character_id: str | None = None
    lie_id: str | None = None
    reason: str = ""


class VerificationRequest(BaseModel):
    """Complete input bundle submitted to ``ContradictionVerifier.verify()``."""

    npc_id: str
    game_time: str = "22:30"
    draft_dialogue: str = ""
    claims: list[StructuredClaim] = Field(default_factory=list)
    proposed_actions: list[ProposedAction] = Field(default_factory=list)

    @field_validator("game_time")
    @classmethod
    def _validate_game_time(cls, value: str) -> str:
        return normalize_game_time_str(value)


# ---------------------------------------------------------------------------
# Output Contracts
# ---------------------------------------------------------------------------


class Violation(BaseModel):
    """Structured explanation of one deterministic rule failure."""

    violation_id: str
    rule_code: RuleCode
    npc_id: str
    offending_claim: str
    expected_world_state: str
    explanation: str
    game_time: str
    severity: Severity


class ClaimEvaluation(BaseModel):
    """Per-claim verdict distinguishing truth, belief, authorized lie, and errors."""

    claim_id: str
    claim_type: ClaimType
    status: VerificationStatus
    matched_source_id: str | None = None
    detail: str


class ActionEvaluation(BaseModel):
    """Per-action approval/rejection verdict from ``check_world_actions()``."""

    action_id: str
    action_type: ActionType
    approved: bool
    status: VerificationStatus
    detail: str


class VerificationResult(BaseModel):
    """Aggregated deterministic verdict returned by ``ContradictionVerifier``."""

    is_valid: bool
    overall_status: VerificationStatus
    npc_id: str
    game_time: str
    claim_evaluations: list[ClaimEvaluation] = Field(default_factory=list)
    action_evaluations: list[ActionEvaluation] = Field(default_factory=list)
    violations: list[Violation] = Field(default_factory=list)
    approved_actions: list[ProposedAction] = Field(default_factory=list)
    fallback_response: str | None = None


class ActionCommitReport(BaseModel):
    """Outcome of attempting to commit verified actions via ``ActionMutationGate``."""

    committed: bool
    applied_action_ids: list[str] = Field(default_factory=list)
    rejected_reason: str | None = None
