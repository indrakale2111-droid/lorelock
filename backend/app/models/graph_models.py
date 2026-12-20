"""Pydantic v2 models for LoreLock's three-layer Temporal Knowledge Graph.

Layers:
    1. ``world_truth``          — Authoritative World State (ground truth)
    2. ``npc_knowledge``        — Per-NPC epistemic scope (``KNOWS`` edges)
    3. ``npc_belief_deception`` — NPC beliefs, authorized cover stories, and prior statements
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from backend.app.graph.time_utils import normalize_game_time_str, parse_game_time

NodeType = Literal["character", "location", "item", "fact", "event"]
LayerType = Literal["world_truth", "npc_knowledge", "npc_belief_deception"]
VitalStatus = Literal["alive", "dead"]
KnowledgeSource = Literal[
    "witnessed",
    "disclosed_by_npc",
    "disclosed_by_player",
    "deduced",
    "background",
]
AuthorizedLieType = Literal["alibi_location", "item_ownership", "event_denial"]


# ---------------------------------------------------------------------------
# Layer 1: Authoritative World Truth (Ground Truth)
# ---------------------------------------------------------------------------


class CharacterNode(BaseModel):
    """A person in the mystery world (victim or suspect)."""

    id: str
    name: str
    role: str
    status: VitalStatus = "alive"
    death_time: str | None = None
    personality: str = ""
    is_suspect: bool = False
    node_type: Literal["character"] = "character"
    layer: Literal["world_truth"] = "world_truth"

    @field_validator("death_time")
    @classmethod
    def _validate_death_time(cls, value: str | None) -> str | None:
        return None if value is None else normalize_game_time_str(value)

    @model_validator(mode="after")
    def _check_dead_has_time(self) -> CharacterNode:
        if self.status == "dead" and self.death_time is None:
            raise ValueError(
                f"Dead character '{self.id}' must specify a death_time (HH:MM)."
            )
        return self


class LocationNode(BaseModel):
    """A room or physical location in the mystery."""

    id: str
    name: str
    description: str = ""
    is_locked: bool = False
    unlock_clue_id: str | None = None
    node_type: Literal["location"] = "location"
    layer: Literal["world_truth"] = "world_truth"


class ItemNode(BaseModel):
    """A physical object or clue in the mystery world."""

    id: str
    name: str
    description: str = ""
    is_clue: bool = False
    exists: bool = True
    node_type: Literal["item"] = "item"
    layer: Literal["world_truth"] = "world_truth"


class FactNode(BaseModel):
    """An atomic world fact or clue that can be known, secret, or discovered."""

    id: str
    summary: str
    fact_type: str = "general"
    is_secret: bool = False
    discovered_by_player: bool = False
    occurred_at: str | None = None
    related_entity_ids: list[str] = Field(default_factory=list)
    node_type: Literal["fact"] = "fact"
    layer: Literal["world_truth"] = "world_truth"

    @field_validator("occurred_at")
    @classmethod
    def _validate_occurred_at(cls, value: str | None) -> str | None:
        return None if value is None else normalize_game_time_str(value)


class EventNode(BaseModel):
    """A timestamped occurrence linking participants and a location."""

    id: str
    summary: str
    timestamp: str
    location_id: str
    participant_ids: list[str] = Field(default_factory=list)
    is_secret: bool = False
    node_type: Literal["event"] = "event"
    layer: Literal["world_truth"] = "world_truth"

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: str) -> str:
        return normalize_game_time_str(value)


# ---------------------------------------------------------------------------
# Layer 2: NPC Knowledge (Epistemic Visibility)
# ---------------------------------------------------------------------------


class KnowledgeRecord(BaseModel):
    """Records when and how an NPC acquired knowledge of a specific FactNode."""

    npc_id: str
    fact_id: str
    since_t: str
    source: KnowledgeSource = "witnessed"
    can_disclose_secret: bool = True
    layer: Literal["npc_knowledge"] = "npc_knowledge"

    @field_validator("since_t")
    @classmethod
    def _validate_since_t(cls, value: str) -> str:
        return normalize_game_time_str(value)


class KnownFactView(BaseModel):
    """Projected view of a fact that an NPC is allowed to know at query time."""

    fact: FactNode
    since_t: str
    source: KnowledgeSource
    can_disclose_secret: bool


# ---------------------------------------------------------------------------
# Layer 3: NPC Beliefs & Authorized Deception
# ---------------------------------------------------------------------------


class BeliefRecord(BaseModel):
    """Something an NPC sincerely believes (even if mistaken relative to Layer 1)."""

    id: str
    npc_id: str
    target_id: str
    belief_type: str
    statement: str
    claimed_location_id: str | None = None
    t_start: str | None = None
    t_end: str | None = None
    since_t: str = "21:00"
    is_accurate: bool | None = None
    layer: Literal["npc_belief_deception"] = "npc_belief_deception"

    @field_validator("t_start", "t_end")
    @classmethod
    def _validate_optional_time(cls, value: str | None) -> str | None:
        return None if value is None else normalize_game_time_str(value)

    @field_validator("since_t")
    @classmethod
    def _validate_since_t(cls, value: str) -> str:
        return normalize_game_time_str(value)

    @model_validator(mode="after")
    def _check_interval(self) -> BeliefRecord:
        if self.t_start is not None and self.t_end is not None:
            if parse_game_time(self.t_end) <= parse_game_time(self.t_start):
                raise ValueError(
                    f"Belief '{self.id}': t_end ({self.t_end}) must be after t_start ({self.t_start})."
                )
        return self


class AuthorizedLieRecord(BaseModel):
    """A story-authored cover story an NPC deliberately tells until broken by evidence.

    Safety invariants enforced by TemporalWorldGraph.register_authorized_lie():
    - Cannot invent nonexistent entities (npc_id, subject_id, claimed_target_id must exist).
    - Cannot reference secret facts the NPC does not know.
    - Cannot claim a dead character was actively at another location after death_time.
    """

    id: str
    npc_id: str
    claim_type: AuthorizedLieType
    subject_id: str
    claimed_target_id: str
    statement: str
    t_start: str
    t_end: str | None = None
    active: bool = True
    broken_by_clue_id: str | None = None
    referenced_fact_ids: list[str] = Field(default_factory=list)
    layer: Literal["npc_belief_deception"] = "npc_belief_deception"

    @field_validator("t_start")
    @classmethod
    def _validate_t_start(cls, value: str) -> str:
        return normalize_game_time_str(value)

    @field_validator("t_end")
    @classmethod
    def _validate_t_end(cls, value: str | None) -> str | None:
        return None if value is None else normalize_game_time_str(value)

    @model_validator(mode="after")
    def _check_interval(self) -> AuthorizedLieRecord:
        if self.t_end is not None:
            if parse_game_time(self.t_end) <= parse_game_time(self.t_start):
                raise ValueError(
                    f"Authorized lie '{self.id}': t_end ({self.t_end}) must be after t_start ({self.t_start})."
                )
        return self


class StatedClaimRecord(BaseModel):
    """Logs what an NPC previously asserted so future turns avoid self-contradiction."""

    id: str
    npc_id: str
    turn_number: int
    game_time: str
    claim_type: str
    subject_id: str
    target_id: str | None = None
    claimed_time: str | None = None
    statement: str
    layer: Literal["npc_belief_deception"] = "npc_belief_deception"

    @field_validator("game_time")
    @classmethod
    def _validate_game_time(cls, value: str) -> str:
        return normalize_game_time_str(value)

    @field_validator("claimed_time")
    @classmethod
    def _validate_claimed_time(cls, value: str | None) -> str | None:
        return None if value is None else normalize_game_time_str(value)


# ---------------------------------------------------------------------------
# Projected Views & Graph Serialization
# ---------------------------------------------------------------------------


class TimelineEntry(BaseModel):
    """One interval of a character's authoritative location timeline."""

    location_id: str
    location_name: str
    t_start: str
    t_end: str | None = None


class CharacterSummary(BaseModel):
    """Public character status summary visible to NPCs at a given time."""

    id: str
    name: str
    role: str
    status_at_time: VitalStatus
    is_suspect: bool


class NpcVisibleWorld(BaseModel):
    """Strictly filtered slice of the world graph that one NPC can see at ``game_time``.

    Unwitnessed secrets are excluded completely and only counted in
    ``hidden_secret_count`` (their IDs and text never appear here).
    """

    npc: CharacterNode
    game_time: str
    known_facts: list[KnownFactView]
    hidden_secret_count: int
    own_true_timeline: list[TimelineEntry]
    own_inventory: list[ItemNode]
    beliefs: list[BeliefRecord]
    active_cover_stories: list[AuthorizedLieRecord]
    prior_statements: list[StatedClaimRecord]
    known_characters: list[CharacterSummary]
    known_locations: list[LocationNode]


class GraphSnapshot(BaseModel):
    """JSON-serializable snapshot of the graph for visualization and persistence."""

    current_game_time: str
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    summary: dict[str, int]
