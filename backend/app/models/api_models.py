"""Pydantic v2 request and response schemas for LoreLock's Phase 5 REST API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.app.benchmark.runner import (
    BenchmarkSuiteResult,
    ComparisonMode,
    ComparisonTurnResult,
)
from backend.app.benchmark.scenarios import PresetScenario
from backend.app.benchmark.telemetry import DashboardMetrics
from backend.app.models.graph_models import GraphSnapshot
from backend.app.models.llm_models import InterrogationPipelineResult
from backend.app.models.verifier_models import ActionCommitReport, VerificationResult


# ---------------------------------------------------------------------------
# Shared UI Projection Models
# ---------------------------------------------------------------------------


class SuspectProfileView(BaseModel):
    id: str
    name: str
    role: str
    status: str
    personality: str
    current_location_id: str | None = None
    current_location_name: str | None = None
    active_cover_story_count: int = 0
    known_fact_count: int = 0
    prior_statement_count: int = 0
    suggested_questions: list[str] = Field(default_factory=list)


class RoomItemView(BaseModel):
    id: str
    name: str
    description: str
    is_clue: bool
    linked_fact_id: str | None = None
    discovered: bool = False


class LocationView(BaseModel):
    id: str
    name: str
    description: str
    is_locked: bool
    unlock_clue_id: str | None = None
    occupants: list[str] = Field(default_factory=list)
    items: list[RoomItemView] = Field(default_factory=list)


class ClueView(BaseModel):
    fact_id: str
    title: str
    summary: str
    fact_type: str
    is_secret: bool
    discovered_by_player: bool
    occurred_at: str | None = None
    related_entity_ids: list[str] = Field(default_factory=list)
    source_item_id: str | None = None
    unlocks_location_id: str | None = None


class InventoryItemView(BaseModel):
    id: str
    name: str
    description: str
    holder: str
    is_clue: bool


class CaseProgressView(BaseModel):
    total_clues: int
    discovered_clues: int
    active_cover_stories_remaining: int
    total_cover_stories: int
    wine_cellar_unlocked: bool
    arsenic_vial_discovered: bool
    case_solved_ready: bool


# ---------------------------------------------------------------------------
# Session Endpoints
# ---------------------------------------------------------------------------


class CreateSessionRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: str | None = Field(
        default=None,
        max_length=128,
        description="Optional custom session ID; UUID generated if omitted.",
    )


class ResetSessionRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: str = Field(min_length=1, max_length=128)


class SessionStateResponse(BaseModel):
    session_id: str
    created_at: str
    last_accessed_at: str
    turn_count: int
    current_game_time: str
    mystery_title: str = "The Midnight Study Murder"
    victim_summary: str = (
        "Lord Julian Vance — found collapsed beside his Study desk at 22:20 "
        "(estimated time of death: 22:15). A faint scent of bitter almonds "
        "lingers over his crystal brandy glass."
    )
    llm_provider: str
    live_gemini_available: bool
    configured_model: str
    suspects: list[SuspectProfileView]
    locations: list[LocationView]
    clues: list[ClueView]
    inventory: list[InventoryItemView]
    case_progress: CaseProgressView
    conversation_history: list[dict[str, Any]]
    preset_scenarios: list[PresetScenario]
    dashboard: DashboardMetrics
    graph: GraphSnapshot


# ---------------------------------------------------------------------------
# Interrogation & Comparison Endpoints
# ---------------------------------------------------------------------------


class InterrogateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: str = Field(min_length=1, max_length=128)
    npc_id: str = Field(min_length=1, max_length=64)
    question: str = Field(min_length=1, max_length=2000)
    game_time: str | None = Field(default=None)


class InterrogateResponse(BaseModel):
    session_id: str
    turn_number: int
    result: InterrogationPipelineResult
    case_progress: CaseProgressView
    clues: list[ClueView]
    locations: list[LocationView]
    suspects: list[SuspectProfileView]
    inventory: list[InventoryItemView]
    dashboard: DashboardMetrics
    graph: GraphSnapshot


class CompareRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: str = Field(min_length=1, max_length=128)
    npc_id: str = Field(min_length=1, max_length=64)
    question: str = Field(min_length=1, max_length=2000)
    game_time: str | None = Field(default=None)
    comparison_mode: ComparisonMode = Field(default="complete_system")
    scenario_id: str | None = Field(default=None)
    commit_lorelock_mutations: bool = Field(default=True)


class CompareResponse(BaseModel):
    session_id: str
    turn_number: int
    comparison: ComparisonTurnResult
    case_progress: CaseProgressView
    clues: list[ClueView] = Field(default_factory=list)
    locations: list[LocationView] = Field(default_factory=list)
    suspects: list[SuspectProfileView] = Field(default_factory=list)
    inventory: list[InventoryItemView] = Field(default_factory=list)
    dashboard: DashboardMetrics
    graph: GraphSnapshot


# ---------------------------------------------------------------------------
# Graph, Clues, Location Inspection & Benchmark Endpoints
# ---------------------------------------------------------------------------


class CluesListResponse(BaseModel):
    session_id: str
    current_game_time: str
    clues: list[ClueView]
    locations: list[LocationView]
    inventory: list[InventoryItemView]
    case_progress: CaseProgressView


class PresentClueRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: str = Field(min_length=1, max_length=128)
    npc_id: str = Field(min_length=1, max_length=64)
    clue_id: str = Field(
        min_length=1,
        max_length=128,
        description="Discovered fact_id (or linked item_id) to present to the suspect.",
    )


class PresentClueResponse(BaseModel):
    session_id: str
    turn_number: int = 0
    npc_id: str
    clue_id: str
    resolved_fact_id: str
    action_verification: VerificationResult
    action_commit: ActionCommitReport
    unlocked_locations: list[str] = Field(default_factory=list)
    broken_cover_stories: list[str] = Field(default_factory=list)
    newly_revealed_clues: list[str] = Field(default_factory=list)
    npc_reaction: InterrogationPipelineResult | None = None
    case_progress: CaseProgressView
    clues: list[ClueView]
    locations: list[LocationView]
    suspects: list[SuspectProfileView]
    inventory: list[InventoryItemView]
    dashboard: DashboardMetrics
    graph: GraphSnapshot


class InspectLocationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: str = Field(min_length=1, max_length=128)
    location_id: str = Field(min_length=1, max_length=64)
    item_id: str | None = Field(default=None)


class InspectLocationResponse(BaseModel):
    session_id: str
    location_id: str
    location_name: str
    access_granted: bool
    message: str
    newly_discovered_fact_ids: list[str] = Field(default_factory=list)
    case_progress: CaseProgressView
    clues: list[ClueView]
    locations: list[LocationView]
    inventory: list[InventoryItemView]
    dashboard: DashboardMetrics
    graph: GraphSnapshot


class BenchmarkStatusResponse(BaseModel):
    session_id: str
    preset_scenarios: list[PresetScenario]
    dashboard: DashboardMetrics
    comparison_history: list[dict[str, Any]] = Field(default_factory=list)


class RunBenchmarkRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: str = Field(min_length=1, max_length=128)
    scenario_ids: list[str] | None = Field(default=None)
    comparison_mode: ComparisonMode = Field(default="complete_system")
    require_live_gemini: bool = Field(default=False)


class RunBenchmarkResponse(BaseModel):
    session_id: str
    suite: BenchmarkSuiteResult
    dashboard: DashboardMetrics


class ApiHealthResponse(BaseModel):
    status: str
    service: str
    version: str
    phase: str
    environment: str
    gemini_model_configured: str
    gemini_api_key_set: bool
    llm_provider: str
    live_gemini_active: bool
    active_sessions: int
    session_store_backend: str
    frontend_dist_ready: bool
