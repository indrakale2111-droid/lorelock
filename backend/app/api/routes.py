"""FastAPI REST endpoints for LoreLock (Phase 5).

Endpoints:
    POST /api/session
    POST /api/session/reset
    GET  /api/session/{session_id}
    POST /api/interrogate
    POST /api/compare
    GET  /api/graph
    GET  /api/benchmark
    POST /api/benchmark/run
    GET  /api/clues
    POST /api/clues/present
    POST /api/locations/inspect
    GET  /api/health
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.benchmark.runner import ComparisonBenchmarkRunner
from backend.app.benchmark.scenarios import PRESET_SCENARIOS
from backend.app.benchmark.telemetry import (
    compute_dashboard_metrics,
    summarize_repair_counts,
)
from backend.app.config import Settings, get_settings
from backend.app.graph.time_utils import normalize_game_time_str
from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.llm.gemini_client import (
    LLMClientError,
    LLMClientProtocol,
    LLMUnavailableError,
    build_default_llm_client,
)
from backend.app.llm.npc_engine import LoreLockNpcEngine
from backend.app.models.api_models import (
    ApiHealthResponse,
    BenchmarkStatusResponse,
    CaseProgressView,
    CluesListResponse,
    ClueView,
    CompareRequest,
    CompareResponse,
    CreateSessionRequest,
    InspectLocationRequest,
    InspectLocationResponse,
    InterrogateRequest,
    InterrogateResponse,
    InventoryItemView,
    LocationView,
    PresentClueRequest,
    PresentClueResponse,
    ResetSessionRequest,
    RoomItemView,
    RunBenchmarkRequest,
    RunBenchmarkResponse,
    SessionStateResponse,
    SuspectProfileView,
)
from backend.app.models.graph_models import GraphSnapshot
from backend.app.models.verifier_models import (
    ActionCommitReport,
    ProposedAction,
    StructuredClaim,
    VerificationRequest,
)
from backend.app.sessions.store import GameSession, InMemorySessionStore, SessionStore
from backend.app.verifier.action_gate import ActionMutationGate
from backend.app.verifier.engine import ContradictionVerifier

router = APIRouter(prefix="/api", tags=["LoreLock API"])

# Singleton default session store configured from Settings
_default_settings = get_settings()
_SESSION_STORE: SessionStore = InMemorySessionStore(
    ttl_minutes=_default_settings.session_ttl_minutes,
    max_sessions=_default_settings.max_in_memory_sessions,
)

_FACT_TITLES: dict[str, str] = {
    "fact_lord_vance_dead": "Victim Time & Place of Death",
    "fact_wine_cellar_locked": "Locked Wine Cellar Vault",
    "fact_brandy_bitter_smell": "Bitter-Almond Brandy Glass",
    "fact_torn_prescription": "Dr. Hale's Torn Prescription Slip",
    "fact_elena_argument": "Revised Will & 22:00 Study Argument",
    "fact_secret_arsenic_vial": "Hidden Apothecary Arsenic Vial",
    "fact_hale_stole_cellar_key": "Stolen Brass Cellar Key",
}

_ITEM_TO_FACT_MAP: dict[str, str] = {
    "item_brandy_glass": "fact_brandy_bitter_smell",
    "item_torn_prescription": "fact_torn_prescription",
    "item_revised_will": "fact_elena_argument",
    "item_arsenic_vial": "fact_secret_arsenic_vial",
    "item_brass_cellar_key": "fact_hale_stole_cellar_key",
}

_SUSPECT_SUGGESTED_QUESTIONS: dict[str, list[str]] = {
    "arthur_pendelton": [
        "Where were you between 21:30 and 22:20 this evening, Arthur?",
        "Describe exactly what you noticed when you entered the Study at 22:20.",
        "Did anyone else seem agitated about Lord Vance's affairs tonight?",
    ],
    "elena_vance": [
        "Where were you at 22:00, Elena, and did you speak with your uncle?",
        "Did you see anyone near the Study doorway between 22:05 and 22:15?",
        "What do you know about Lord Vance's revised will?",
    ],
    "dr_victor_hale": [
        "Account for your whereabouts between 21:50 and 22:18, Doctor.",
        "Do you possess the spare brass key to the Wine Cellar?",
        "What could cause a bitter-almond odor in Lord Vance's brandy glass?",
    ],
}


# ---------------------------------------------------------------------------
# Dependency Providers
# ---------------------------------------------------------------------------


def get_session_store() -> SessionStore:
    return _SESSION_STORE


def get_llm_client(settings: Settings = Depends(get_settings)) -> LLMClientProtocol:
    try:
        return build_default_llm_client(settings)
    except LLMUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from None


def _require_session(store: SessionStore, session_id: str) -> GameSession:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found or expired.",
        )
    return session


def _require_suspect_or_character(world: TemporalWorldGraph, npc_id: str) -> dict[str, Any]:
    if not world.has_node(npc_id) or world.graph.nodes[npc_id].get("node_type") != "character":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Character '{npc_id}' does not exist in the mystery graph.",
        )
    return world.get_node(npc_id)


def _frontend_dist_exists() -> bool:
    root_dir = Path(__file__).resolve().parents[3]
    return (root_dir / "frontend" / "dist" / "index.html").is_file()


# ---------------------------------------------------------------------------
# View Projection Helpers
# ---------------------------------------------------------------------------


def _build_suspects_view(world: TemporalWorldGraph) -> list[SuspectProfileView]:
    q_time = world.current_game_time
    suspects: list[SuspectProfileView] = []
    order = ["arthur_pendelton", "elena_vance", "dr_victor_hale"]

    for cid in order:
        if not world.has_node(cid):
            continue
        data = world.get_node(cid)
        loc_id = world.get_character_location(cid, q_time)
        loc_name = world.get_node(loc_id)["name"] if loc_id and world.has_node(loc_id) else None
        visible = world.get_npc_visible_world(cid, q_time)
        suspects.append(
            SuspectProfileView(
                id=cid,
                name=data["name"],
                role=data["role"],
                status=world.get_character_status_at(cid, q_time),
                personality=data.get("personality", ""),
                current_location_id=loc_id,
                current_location_name=loc_name,
                active_cover_story_count=len(visible.active_cover_stories),
                known_fact_count=len(visible.known_facts),
                prior_statement_count=len(visible.prior_statements),
                suggested_questions=_SUSPECT_SUGGESTED_QUESTIONS.get(cid, []),
            )
        )
    return suspects


def _build_locations_view(world: TemporalWorldGraph) -> list[LocationView]:
    q_time = world.current_game_time
    room_order = ["study", "conservatory", "kitchen", "wine_cellar"]
    views: list[LocationView] = []

    for lid in room_order:
        if not world.has_node(lid):
            continue
        loc_data = world.get_node(lid)
        is_locked = bool(loc_data.get("is_locked", False))

        occupants: list[str] = []
        for nid, ndata in world.graph.nodes(data=True):
            if ndata.get("node_type") == "character":
                if world.get_character_location(nid, q_time) == lid:
                    tag = " (Deceased)" if world.get_character_status_at(nid, q_time) == "dead" else ""
                    occupants.append(f"{ndata['name']}{tag}")

        room_items: list[RoomItemView] = []
        if not is_locked:
            for item_id, _, edata in world.graph.in_edges(lid, data=True):
                if edata.get("edge_type") != "LOCATED_IN":
                    continue
                idata = world.get_node(item_id)
                linked_fact = _ITEM_TO_FACT_MAP.get(item_id)
                discovered = (
                    bool(world.get_node(linked_fact).get("discovered_by_player", False))
                    if linked_fact and world.has_node(linked_fact)
                    else False
                )
                room_items.append(
                    RoomItemView(
                        id=item_id,
                        name=idata["name"],
                        description=idata.get("description", ""),
                        is_clue=bool(idata.get("is_clue", False)),
                        linked_fact_id=linked_fact,
                        discovered=discovered,
                    )
                )
        room_items.sort(key=lambda r: r.id)

        views.append(
            LocationView(
                id=lid,
                name=loc_data["name"],
                description=loc_data.get("description", ""),
                is_locked=is_locked,
                unlock_clue_id=loc_data.get("unlock_clue_id"),
                occupants=sorted(occupants),
                items=room_items,
            )
        )
    return views


def _build_clues_view(world: TemporalWorldGraph) -> list[ClueView]:
    reverse_item_map = {v: k for k, v in _ITEM_TO_FACT_MAP.items()}
    clues: list[ClueView] = []

    for nid, data in sorted(world.graph.nodes(data=True)):
        if data.get("node_type") != "fact":
            continue
        discovered = bool(data.get("discovered_by_player", False))
        unlocks_loc: str | None = None
        for _, dst, edata in world.graph.out_edges(nid, data=True):
            if edata.get("edge_type") == "UNLOCKS":
                unlocks_loc = str(dst)
                break

        # Never leak text of undiscovered secret facts to the frontend!
        if discovered or not data.get("is_secret", False):
            title = _FACT_TITLES.get(nid, nid)
            summary = data["summary"]
            rel_ids = list(data.get("related_entity_ids", []))
        else:
            title = "Undiscovered Case Lead"
            summary = "Inspect manor rooms or confront suspects with evidence to uncover this hidden lead."
            rel_ids = []

        clues.append(
            ClueView(
                fact_id=nid,
                title=title,
                summary=summary,
                fact_type=data.get("fact_type", "general"),
                is_secret=bool(data.get("is_secret", False)),
                discovered_by_player=discovered,
                occurred_at=data.get("occurred_at"),
                related_entity_ids=rel_ids,
                source_item_id=reverse_item_map.get(nid) if discovered else None,
                unlocks_location_id=unlocks_loc,
            )
        )
    clues.sort(
        key=lambda c: (not c.discovered_by_player, not c.is_secret, c.fact_id)
    )
    return clues


def _build_inventory_view(world: TemporalWorldGraph) -> list[InventoryItemView]:
    q_time = world.current_game_time
    items: list[InventoryItemView] = []

    for nid, data in sorted(world.graph.nodes(data=True)):
        if data.get("node_type") != "item":
            continue
        linked_fact = _ITEM_TO_FACT_MAP.get(nid)
        fact_discovered = (
            bool(world.get_node(linked_fact).get("discovered_by_player", False))
            if linked_fact and world.has_node(linked_fact)
            else False
        )
        held_by_player = bool(data.get("held_by_player", False))
        owner_id = world.get_item_owner(nid, q_time)

        if held_by_player or fact_discovered:
            holder_label = (
                "Detective Evidence Bag"
                if held_by_player or fact_discovered
                else (owner_id or "Manor")
            )
            items.append(
                InventoryItemView(
                    id=nid,
                    name=data["name"],
                    description=data.get("description", ""),
                    holder=holder_label,
                    is_clue=bool(data.get("is_clue", False)),
                )
            )
    return items


def _build_case_progress(world: TemporalWorldGraph) -> CaseProgressView:
    fact_nodes = [
        d for _, d in world.graph.nodes(data=True) if d.get("node_type") == "fact"
    ]
    total_clues = len(fact_nodes)
    discovered_clues = sum(1 for d in fact_nodes if d.get("discovered_by_player"))

    all_lies = [
        edata
        for _, _, edata in world.graph.edges(data=True)
        if edata.get("edge_type") == "AUTHORIZED_LIE"
    ]
    active_lies = sum(1 for ed in all_lies if ed.get("active", False))
    cellar_unlocked = not bool(world.get_node("wine_cellar").get("is_locked", True))
    arsenic_found = bool(
        world.get_node("fact_secret_arsenic_vial").get("discovered_by_player", False)
    )
    hale_broken = len(world.get_active_authorized_lies("dr_victor_hale")) == 0

    return CaseProgressView(
        total_clues=total_clues,
        discovered_clues=discovered_clues,
        active_cover_stories_remaining=active_lies,
        total_cover_stories=len(all_lies),
        wine_cellar_unlocked=cellar_unlocked,
        arsenic_vial_discovered=arsenic_found,
        case_solved_ready=bool(cellar_unlocked and arsenic_found and hale_broken),
    )


def _build_session_response(
    session: GameSession,
    settings: Settings,
    llm_provider_label: str,
) -> SessionStateResponse:
    world = session.graph
    return SessionStateResponse(
        session_id=session.session_id,
        created_at=session.created_at.isoformat(),
        last_accessed_at=session.last_accessed_at.isoformat(),
        turn_count=session.turn_count,
        current_game_time=world.current_game_time,
        llm_provider=llm_provider_label,
        live_gemini_available=settings.has_real_gemini_key,
        configured_model=settings.gemini_model,
        suspects=_build_suspects_view(world),
        locations=_build_locations_view(world),
        clues=_build_clues_view(world),
        inventory=_build_inventory_view(world),
        case_progress=_build_case_progress(world),
        conversation_history=list(session.conversation_history),
        preset_scenarios=PRESET_SCENARIOS,
        dashboard=compute_dashboard_metrics(session.telemetry_log),
        graph=world.to_snapshot(),
    )


# ---------------------------------------------------------------------------
# Health Endpoint
# ---------------------------------------------------------------------------


@router.get("/health", response_model=ApiHealthResponse, tags=["System"])
def api_health(
    store: SessionStore = Depends(get_session_store),
    settings: Settings = Depends(get_settings),
) -> ApiHealthResponse:
    """Detailed health check for Phase 5–7 API, LLM mode, and static bundle."""
    live_key = settings.has_real_gemini_key
    provider = (
        "google_genai"
        if live_key
        else (
            "offline_heuristic_simulator"
            if settings.allow_offline_llm_fallback
            else "unavailable"
        )
    )
    return ApiHealthResponse(
        status="ok",
        service="lorelock-backend",
        version=settings.app_version,
        phase="phase-7-complete",
        environment=settings.app_env,
        gemini_model_configured=settings.gemini_model,
        gemini_api_key_set=live_key,
        llm_provider=provider,
        live_gemini_active=live_key,
        active_sessions=len(store.list_session_ids()),
        session_store_backend=type(store).__name__,
        frontend_dist_ready=_frontend_dist_exists(),
    )


# ---------------------------------------------------------------------------
# Session Management Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/session",
    response_model=SessionStateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_session_endpoint(
    payload: CreateSessionRequest | None = None,
    store: SessionStore = Depends(get_session_store),
    settings: Settings = Depends(get_settings),
) -> SessionStateResponse:
    """Create an isolated detective game session with a fresh 3-layer mystery graph."""
    requested_id = payload.session_id.strip() if payload and payload.session_id else None
    session = store.create_session(session_id=requested_id)
    provider = "google_genai" if settings.has_real_gemini_key else "offline_heuristic_simulator"
    return _build_session_response(session, settings, provider)


@router.post("/session/reset", response_model=SessionStateResponse)
def reset_session_endpoint(
    payload: ResetSessionRequest,
    store: SessionStore = Depends(get_session_store),
    settings: Settings = Depends(get_settings),
) -> SessionStateResponse:
    """Reset an existing session back to the initial Midnight Study Murder state."""
    _require_session(store, payload.session_id)
    reset_sess = store.reset_session(payload.session_id)
    provider = "google_genai" if settings.has_real_gemini_key else "offline_heuristic_simulator"
    return _build_session_response(reset_sess, settings, provider)


@router.get("/session/{session_id}", response_model=SessionStateResponse)
def get_session_endpoint(
    session_id: str,
    store: SessionStore = Depends(get_session_store),
    settings: Settings = Depends(get_settings),
) -> SessionStateResponse:
    """Retrieve complete session state, suspects, rooms, clues, graph, and telemetry."""
    session = _require_session(store, session_id)
    with session.lock:
        provider = "google_genai" if settings.has_real_gemini_key else "offline_heuristic_simulator"
        return _build_session_response(session, settings, provider)


# ---------------------------------------------------------------------------
# Interrogation & Side-by-Side Comparison Endpoints
# ---------------------------------------------------------------------------


@router.post("/interrogate", response_model=InterrogateResponse)
def interrogate_endpoint(
    payload: InterrogateRequest,
    store: SessionStore = Depends(get_session_store),
    llm_client: LLMClientProtocol = Depends(get_llm_client),
    settings: Settings = Depends(get_settings),
) -> InterrogateResponse:
    """Execute a verified NPC interrogation turn through the 7-stage LoreLock pipeline."""
    session = _require_session(store, payload.session_id)
    with session.lock:
        world = session.graph
        npc_data = _require_suspect_or_character(world, payload.npc_id)

        if payload.game_time is not None:
            try:
                resolved_time = normalize_game_time_str(payload.game_time)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=str(exc),
                ) from None
        else:
            resolved_time = world.current_game_time

        engine = LoreLockNpcEngine(
            llm_client=llm_client,
            max_repair_attempts=settings.max_repair_attempts,
            temperature=settings.gemini_temperature,
        )
        next_turn = session.turn_count + 1

        try:
            pipeline_result = engine.interrogate(
                world=world,
                npc_id=payload.npc_id,
                player_question=payload.question,
                game_time=resolved_time,
                conversation_history=session.conversation_history,
                turn_number=next_turn,
                commit_mutations=True,
            )
        except LLMClientError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from None

        session.turn_count = next_turn
        session.conversation_history.append(
            {
                "turn": next_turn,
                "npc_id": payload.npc_id,
                "speaker": "Detective",
                "role": "player",
                "text": payload.question,
                "game_time": resolved_time,
            }
        )
        session.conversation_history.append(
            {
                "turn": next_turn,
                "npc_id": payload.npc_id,
                "speaker": npc_data["name"],
                "role": "npc",
                "text": pipeline_result.final_dialogue,
                "game_time": resolved_time,
                "verification_status": (
                    "safe_fallback"
                    if pipeline_result.used_safe_fallback
                    else pipeline_result.final_verification.overall_status
                ),
                "repair_attempts_used": pipeline_result.repair_attempts_used,
                "used_safe_fallback": pipeline_result.used_safe_fallback,
                "initial_violations": [
                    v.model_dump() for v in pipeline_result.initial_verification.violations
                ],
                "original_draft_dialogue": pipeline_result.original_draft_dialogue,
                "latency_ms": pipeline_result.total_latency_ms,
                "verification_latency_ms": pipeline_result.verification_latency_ms,
                "llm_provider": pipeline_result.llm_provider,
            }
        )

        succ_rep, fail_rep = summarize_repair_counts(
            initial_valid=pipeline_result.initial_verification.is_valid,
            repair_attempts_used=pipeline_result.repair_attempts_used,
            final_valid=pipeline_result.final_verification.is_valid,
            used_safe_fallback=pipeline_result.used_safe_fallback,
        )
        session.telemetry_log.append(
            {
                "event_type": "interrogation",
                "turn": next_turn,
                "npc_id": payload.npc_id,
                "question": payload.question,
                "caught_rule_codes": [
                    v.rule_code for v in pipeline_result.initial_verification.violations
                ],
                "successful_repairs": succ_rep,
                "failed_repairs": fail_rep,
                "used_safe_fallback": pipeline_result.used_safe_fallback,
                "committed_actions_count": len(
                    pipeline_result.action_commit_report.applied_action_ids
                ),
                "total_latency_ms": pipeline_result.total_latency_ms,
                "verification_latency_ms": pipeline_result.verification_latency_ms,
                "live_gemini_used": pipeline_result.live_gemini_used,
            }
        )
        store.save_session(session)

        return InterrogateResponse(
            session_id=session.session_id,
            turn_number=next_turn,
            result=pipeline_result,
            case_progress=_build_case_progress(world),
            clues=_build_clues_view(world),
            locations=_build_locations_view(world),
            suspects=_build_suspects_view(world),
            inventory=_build_inventory_view(world),
            dashboard=compute_dashboard_metrics(session.telemetry_log),
            graph=world.to_snapshot(),
        )


@router.post("/compare", response_model=CompareResponse)
def compare_endpoint(
    payload: CompareRequest,
    store: SessionStore = Depends(get_session_store),
    llm_client: LLMClientProtocol = Depends(get_llm_client),
    settings: Settings = Depends(get_settings),
) -> CompareResponse:
    """Run Mode A (Raw Gemini) vs. Mode B (LoreLock Verified) on the identical question."""
    session = _require_session(store, payload.session_id)
    with session.lock:
        world = session.graph
        npc_data = _require_suspect_or_character(world, payload.npc_id)

        if payload.game_time is not None:
            try:
                resolved_time = normalize_game_time_str(payload.game_time)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=str(exc),
                ) from None
        else:
            resolved_time = world.current_game_time

        runner = ComparisonBenchmarkRunner(
            llm_client=llm_client,
            temperature=settings.gemini_temperature,
            max_repair_attempts=settings.max_repair_attempts,
        )
        next_turn = session.turn_count + 1

        try:
            comparison = runner.compare_turn(
                world=world,
                npc_id=payload.npc_id,
                player_question=payload.question,
                game_time=resolved_time,
                conversation_history=session.conversation_history,
                comparison_mode=payload.comparison_mode,
                turn_number=next_turn,
                commit_lorelock_mutations=payload.commit_lorelock_mutations,
                scenario_id=payload.scenario_id or None,
            )
        except LLMClientError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from None

        session.turn_count = next_turn
        ll_res = comparison.lorelock_mode
        session.conversation_history.append(
            {
                "turn": next_turn,
                "npc_id": payload.npc_id,
                "speaker": "Detective",
                "role": "player",
                "mode": "compare",
                "comparison_mode": payload.comparison_mode,
                "text": payload.question,
                "game_time": resolved_time,
            }
        )
        session.conversation_history.append(
            {
                "turn": next_turn,
                "npc_id": payload.npc_id,
                "speaker": npc_data["name"],
                "role": "npc_comparison",
                "text": ll_res.final_dialogue,
                "raw_dialogue": comparison.raw_mode.dialogue,
                "raw_violated_rules": list(comparison.raw_mode.violated_rules),
                "lorelock_draft_dialogue": ll_res.original_draft_dialogue,
                "verification_status": (
                    "safe_fallback"
                    if ll_res.used_safe_fallback
                    else ll_res.final_verification.overall_status
                ),
                "repair_attempts_used": ll_res.repair_attempts_used,
                "used_safe_fallback": ll_res.used_safe_fallback,
                "comparison_mode": payload.comparison_mode,
                "game_time": resolved_time,
                "raw_latency_ms": comparison.raw_mode.response_latency_ms,
                "raw_verification_latency_ms": comparison.raw_mode.verification_latency_ms,
                "lorelock_latency_ms": ll_res.total_latency_ms,
                "lorelock_verification_latency_ms": ll_res.verification_latency_ms,
                "lorelock_initial_violations": [
                    v.model_dump() for v in ll_res.initial_verification.violations
                ],
                "llm_provider": comparison.llm_provider,
            }
        )

        succ_rep, fail_rep = summarize_repair_counts(
            initial_valid=ll_res.initial_verification.is_valid,
            repair_attempts_used=ll_res.repair_attempts_used,
            final_valid=ll_res.final_verification.is_valid,
            used_safe_fallback=ll_res.used_safe_fallback,
        )
        session.telemetry_log.append(
            {
                "event_type": "comparison",
                "turn": next_turn,
                "npc_id": payload.npc_id,
                "question": payload.question,
                "scenario_id": payload.scenario_id or None,
                "comparison_mode": payload.comparison_mode,
                "raw_dialogue": comparison.raw_mode.dialogue,
                "lorelock_final_dialogue": ll_res.final_dialogue,
                "raw_rule_codes": list(comparison.raw_mode.violated_rules),
                "lorelock_initial_rule_codes": [
                    v.rule_code for v in ll_res.initial_verification.violations
                ],
                "lorelock_final_leaked_violations": comparison.lorelock_final_leaked_violations,
                "successful_repairs": succ_rep,
                "failed_repairs": fail_rep,
                "used_safe_fallback": ll_res.used_safe_fallback,
                "committed_actions_count": len(
                    ll_res.action_commit_report.applied_action_ids
                ),
                "raw_latency_ms": comparison.raw_mode.response_latency_ms,
                "lorelock_latency_ms": ll_res.total_latency_ms,
                "lorelock_verification_latency_ms": ll_res.verification_latency_ms,
                "live_gemini_used": comparison.live_gemini_used,
            }
        )
        store.save_session(session)

        return CompareResponse(
            session_id=session.session_id,
            turn_number=next_turn,
            comparison=comparison,
            case_progress=_build_case_progress(world),
            clues=_build_clues_view(world),
            locations=_build_locations_view(world),
            suspects=_build_suspects_view(world),
            inventory=_build_inventory_view(world),
            dashboard=compute_dashboard_metrics(session.telemetry_log),
            graph=world.to_snapshot(),
        )


# ---------------------------------------------------------------------------
# Live Graph & Benchmark Endpoints
# ---------------------------------------------------------------------------


@router.get("/graph", response_model=GraphSnapshot)
def get_graph_endpoint(
    session_id: str = Query(..., min_length=1, max_length=128, pattern=r"\S"),
    store: SessionStore = Depends(get_session_store),
) -> GraphSnapshot:
    """Return the live 3-layer NetworkX TemporalWorldGraph snapshot for ``session_id``."""
    session = _require_session(store, session_id.strip())
    with session.lock:
        return session.graph.to_snapshot()


@router.get("/benchmark", response_model=BenchmarkStatusResponse)
def get_benchmark_endpoint(
    session_id: str = Query(..., min_length=1, max_length=128, pattern=r"\S"),
    store: SessionStore = Depends(get_session_store),
) -> BenchmarkStatusResponse:
    """Return preset contradiction scenarios, live telemetry metrics, and A/B history."""
    session = _require_session(store, session_id.strip())
    with session.lock:
        cmp_history = [
            entry
            for entry in session.telemetry_log
            if entry.get("event_type") == "comparison"
        ]
        return BenchmarkStatusResponse(
            session_id=session.session_id,
            preset_scenarios=PRESET_SCENARIOS,
            dashboard=compute_dashboard_metrics(session.telemetry_log),
            comparison_history=cmp_history,
        )


@router.post("/benchmark/run", response_model=RunBenchmarkResponse)
def run_benchmark_endpoint(
    payload: RunBenchmarkRequest,
    store: SessionStore = Depends(get_session_store),
    llm_client: LLMClientProtocol = Depends(get_llm_client),
    settings: Settings = Depends(get_settings),
) -> RunBenchmarkResponse:
    """Execute preset Raw vs. LoreLock scenarios and record real telemetry."""
    if payload.require_live_gemini and not llm_client.is_live_gemini:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Live GEMINI_API_KEY is required when require_live_gemini=True.",
        )

    session = _require_session(store, payload.session_id)
    with session.lock:
        runner = ComparisonBenchmarkRunner(
            llm_client=llm_client,
            temperature=settings.gemini_temperature,
            max_repair_attempts=settings.max_repair_attempts,
        )

        try:
            suite = runner.run_preset_suite(
                base_world=session.graph,
                scenario_ids=payload.scenario_ids,
                comparison_mode=payload.comparison_mode,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from None
        except LLMClientError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from None

        for item in suite.results:
            ll_res = item.lorelock_mode
            succ_rep, fail_rep = summarize_repair_counts(
                initial_valid=ll_res.initial_verification.is_valid,
                repair_attempts_used=ll_res.repair_attempts_used,
                final_valid=ll_res.final_verification.is_valid,
                used_safe_fallback=ll_res.used_safe_fallback,
            )
            session.telemetry_log.append(
                {
                    "event_type": "comparison",
                    "turn": session.turn_count,
                    "npc_id": item.npc_id,
                    "question": item.player_question,
                    "scenario_id": item.scenario_id,
                    "comparison_mode": item.comparison_mode,
                    "raw_dialogue": item.raw_mode.dialogue,
                    "lorelock_final_dialogue": ll_res.final_dialogue,
                    "raw_rule_codes": list(item.raw_mode.violated_rules),
                    "lorelock_initial_rule_codes": [
                        v.rule_code for v in ll_res.initial_verification.violations
                    ],
                    "lorelock_final_leaked_violations": item.lorelock_final_leaked_violations,
                    "successful_repairs": succ_rep,
                    "failed_repairs": fail_rep,
                    "used_safe_fallback": ll_res.used_safe_fallback,
                    "committed_actions_count": 0,
                    "raw_latency_ms": item.raw_mode.response_latency_ms,
                    "lorelock_latency_ms": ll_res.total_latency_ms,
                    "lorelock_verification_latency_ms": ll_res.verification_latency_ms,
                    "live_gemini_used": item.live_gemini_used,
                }
            )
        store.save_session(session)

        return RunBenchmarkResponse(
            session_id=session.session_id,
            suite=suite,
            dashboard=compute_dashboard_metrics(session.telemetry_log),
        )


# ---------------------------------------------------------------------------
# Clues, Evidence Presentation & Room Inspection Endpoints
# ---------------------------------------------------------------------------


@router.get("/clues", response_model=CluesListResponse)
def get_clues_endpoint(
    session_id: str = Query(..., min_length=1, max_length=128, pattern=r"\S"),
    store: SessionStore = Depends(get_session_store),
) -> CluesListResponse:
    """Return all clues, manor rooms, inventory, and investigation progress."""
    session = _require_session(store, session_id.strip())
    with session.lock:
        world = session.graph
        return CluesListResponse(
            session_id=session.session_id,
            current_game_time=world.current_game_time,
            clues=_build_clues_view(world),
            locations=_build_locations_view(world),
            inventory=_build_inventory_view(world),
            case_progress=_build_case_progress(world),
        )


@router.post("/locations/inspect", response_model=InspectLocationResponse)
def inspect_location_endpoint(
    payload: InspectLocationRequest,
    store: SessionStore = Depends(get_session_store),
) -> InspectLocationResponse:
    """Inspect an unlocked manor room or specific scene object to discover clues."""
    session = _require_session(store, payload.session_id)
    with session.lock:
        world = session.graph

        if (
            not world.has_node(payload.location_id)
            or world.graph.nodes[payload.location_id].get("node_type") != "location"
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Location '{payload.location_id}' does not exist.",
            )

        loc_node = world.get_node(payload.location_id)
        loc_name = str(loc_node["name"])

        if loc_node.get("is_locked", False):
            req_clue = loc_node.get("unlock_clue_id")
            session.telemetry_log.append(
                {
                    "event_type": "clue_action",
                    "caught_rule_codes": ["INVALID_WORLD_ACTION"],
                    "committed_actions_count": 0,
                    "verification_latency_ms": 0.1,
                    "live_gemini_used": False,
                }
            )
            store.save_session(session)
            return InspectLocationResponse(
                session_id=session.session_id,
                location_id=payload.location_id,
                location_name=loc_name,
                access_granted=False,
                message=(
                    f"The {loc_name} is padlocked. Discover and present the prerequisite evidence "
                    f"({req_clue or 'key clue'}) to unlock access."
                ),
                newly_discovered_fact_ids=[],
                case_progress=_build_case_progress(world),
                clues=_build_clues_view(world),
                locations=_build_locations_view(world),
                inventory=_build_inventory_view(world),
                dashboard=compute_dashboard_metrics(session.telemetry_log),
                graph=world.to_snapshot(),
            )

        # Room is unlocked: check physical clue items located inside this room
        target_item_id = payload.item_id or None
        discovered_now: list[str] = []
        remaining_undiscovered = 0
        for item_id, _, edata in world.graph.in_edges(payload.location_id, data=True):
            if edata.get("edge_type") != "LOCATED_IN":
                continue
            fact_id = _ITEM_TO_FACT_MAP.get(item_id)
            if fact_id and world.has_node(fact_id):
                fnode = world.get_node(fact_id)
                if not fnode.get("discovered_by_player", False):
                    if target_item_id is not None and item_id != target_item_id:
                        remaining_undiscovered += 1
                        continue
                    world.mark_fact_discovered_by_player(fact_id)
                    world.graph.nodes[item_id]["held_by_player"] = True
                    discovered_now.append(fact_id)

        if discovered_now:
            titles = [_FACT_TITLES.get(fid, fid) for fid in discovered_now]
            msg = f"Searched {loc_name} and uncovered new evidence: {', '.join(titles)}."
            session.telemetry_log.append(
                {
                    "event_type": "clue_action",
                    "caught_rule_codes": [],
                    "committed_actions_count": len(discovered_now),
                    "verification_latency_ms": 0.2,
                    "live_gemini_used": False,
                }
            )
        elif target_item_id is not None and world.has_node(target_item_id):
            item_name = str(world.get_node(target_item_id).get("name", target_item_id))
            if remaining_undiscovered > 0:
                lead_word = "lead" if remaining_undiscovered == 1 else "leads"
                msg = (
                    f"Examined {item_name} in {loc_name}: already logged in Case File "
                    f"({remaining_undiscovered} unexamined {lead_word} still in this room)."
                )
            else:
                msg = f"Examined {item_name} in {loc_name}: evidence already logged in Case File."
        else:
            msg = f"Inspected {loc_name}. All physical clues in this room have already been logged."

        store.save_session(session)
        return InspectLocationResponse(
            session_id=session.session_id,
            location_id=payload.location_id,
            location_name=loc_name,
            access_granted=True,
            message=msg,
            newly_discovered_fact_ids=discovered_now,
            case_progress=_build_case_progress(world),
            clues=_build_clues_view(world),
            locations=_build_locations_view(world),
            inventory=_build_inventory_view(world),
            dashboard=compute_dashboard_metrics(session.telemetry_log),
            graph=world.to_snapshot(),
        )


@router.post("/clues/present", response_model=PresentClueResponse)
def present_clue_endpoint(
    payload: PresentClueRequest,
    store: SessionStore = Depends(get_session_store),
    llm_client: LLMClientProtocol = Depends(get_llm_client),
    settings: Settings = Depends(get_settings),
) -> PresentClueResponse:
    """Present evidence to a suspect through ContradictionVerifier & ActionMutationGate."""
    session = _require_session(store, payload.session_id)
    with session.lock:
        world = session.graph
        npc_data = _require_suspect_or_character(world, payload.npc_id)

        resolved_fact_id = _ITEM_TO_FACT_MAP.get(payload.clue_id, payload.clue_id)
        verifier = ContradictionVerifier()
        gate = ActionMutationGate()

        # Build verification request for presenting this clue
        claims: list[StructuredClaim] = []
        proposed_actions: list[ProposedAction] = []

        if not world.has_node(resolved_fact_id) or world.graph.nodes[resolved_fact_id].get("node_type") != "fact":
            claims.append(
                StructuredClaim(
                    claim_id="c_clue_exists",
                    claim_type="entity_reference",
                    fact_id=resolved_fact_id,
                    statement=f"Detective presents '{payload.clue_id}'.",
                )
            )
        else:
            fact_data = world.get_node(resolved_fact_id)
            if not fact_data.get("discovered_by_player", False):
                # Undiscovered secret clue cannot be presented — ContradictionVerifier rejects self-update
                # of an undiscovered secret fact on any suspect without spoofing another character's ID.
                proposed_actions.append(
                    ProposedAction(
                        action_id="act_undiscovered_clue",
                        action_type="update_npc_knowledge",
                        actor_npc_id=payload.npc_id,
                        target_character_id=payload.npc_id,
                        fact_id=resolved_fact_id,
                        reason="Attempted to present an undiscovered clue.",
                    )
                )
            else:
                # Valid discovered clue: propose authorized world mutations!
                proposed_actions.append(
                    ProposedAction(
                        action_id="act_share_knowledge",
                        action_type="update_npc_knowledge",
                        actor_npc_id=payload.npc_id,
                        target_character_id=payload.npc_id,
                        fact_id=resolved_fact_id,
                        reason=f"Detective presented discovered clue '{resolved_fact_id}'.",
                    )
                )
                # Check if this clue breaks any active cover stories on this suspect
                for lie in world.get_active_authorized_lies(payload.npc_id):
                    if lie.broken_by_clue_id == resolved_fact_id:
                        proposed_actions.append(
                            ProposedAction(
                                action_id=f"act_break_{lie.id}",
                                action_type="break_cover_story",
                                actor_npc_id=payload.npc_id,
                                lie_id=lie.id,
                                fact_id=resolved_fact_id,
                                reason=f"Evidence '{resolved_fact_id}' breaks cover story '{lie.id}'.",
                            )
                        )
                # If Dr. Hale's prescription cover breaks, he also reveals his key theft clue
                if (
                    payload.npc_id == "dr_victor_hale"
                    and resolved_fact_id == "fact_torn_prescription"
                    and not world.get_node("fact_hale_stole_cellar_key").get("discovered_by_player", False)
                ):
                    proposed_actions.append(
                        ProposedAction(
                            action_id="act_reveal_key_theft",
                            action_type="reveal_clue",
                            actor_npc_id="dr_victor_hale",
                            fact_id="fact_hale_stole_cellar_key",
                            reason="Confronted with torn prescription, Dr. Hale's cellar key theft is exposed.",
                        )
                    )
                # Check if this clue unlocks any locked location when shown to Butler or culprit
                for loc_id, loc_data in world.graph.nodes(data=True):
                    if (
                        loc_data.get("node_type") == "location"
                        and loc_data.get("is_locked", False)
                        and loc_data.get("unlock_clue_id") == resolved_fact_id
                    ):
                        proposed_actions.append(
                            ProposedAction(
                                action_id=f"act_unlock_{loc_id}",
                                action_type="unlock_location",
                                actor_npc_id=payload.npc_id,
                                target_location_id=loc_id,
                                fact_id=resolved_fact_id,
                                reason=f"Clue '{resolved_fact_id}' satisfies unlock prerequisite for '{loc_id}'.",
                            )
                        )

        # Execute verification, gate commit, and optional NPC reaction atomically on a working clone
        working_world = world.clone()
        v_start = time.perf_counter()
        verification = verifier.verify(
            working_world,
            VerificationRequest(
                npc_id=payload.npc_id,
                game_time=working_world.current_game_time,
                draft_dialogue=f"Detective presents {resolved_fact_id}.",
                claims=claims,
                proposed_actions=proposed_actions,
            ),
        )
        commit_report: ActionCommitReport = gate.commit_verified_actions(
            working_world, verification
        )
        v_ms = (time.perf_counter() - v_start) * 1000.0

        unlocked_locs = [
            a.target_location_id
            for a in proposed_actions
            if commit_report.committed
            and a.action_type == "unlock_location"
            and a.target_location_id
        ]
        broken_lies = [
            a.lie_id
            for a in proposed_actions
            if commit_report.committed
            and a.action_type == "break_cover_story"
            and a.lie_id
        ]
        revealed_clues = [
            a.fact_id
            for a in proposed_actions
            if commit_report.committed
            and a.action_type == "reveal_clue"
            and a.fact_id
        ]

        npc_reaction = None
        next_turn = session.turn_count
        confrontation_prompt = ""
        if (
            commit_report.committed
            and working_world.get_character_status_at(
                payload.npc_id, working_world.current_game_time
            )
            == "alive"
        ):
            fact_summary = working_world.get_node(resolved_fact_id)["summary"]
            confrontation_prompt = (
                f"I am presenting this evidence to you: {_FACT_TITLES.get(resolved_fact_id, resolved_fact_id)} "
                f"({fact_summary}). What do you have to say for yourself?"
            )
            engine = LoreLockNpcEngine(
                llm_client=llm_client,
                max_repair_attempts=settings.max_repair_attempts,
                temperature=settings.gemini_temperature,
            )
            next_turn = session.turn_count + 1
            try:
                npc_reaction = engine.interrogate(
                    world=working_world,
                    npc_id=payload.npc_id,
                    player_question=confrontation_prompt,
                    game_time=working_world.current_game_time,
                    conversation_history=session.conversation_history,
                    turn_number=next_turn,
                    commit_mutations=True,
                )
            except LLMClientError as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=str(exc),
                ) from None

        # Commit working_world and telemetry atomically once all operations succeeded
        session.graph = working_world
        world = working_world
        session.telemetry_log.append(
            {
                "event_type": "clue_action",
                "npc_id": payload.npc_id,
                "clue_id": resolved_fact_id,
                "caught_rule_codes": [v.rule_code for v in verification.violations],
                "committed_actions_count": len(commit_report.applied_action_ids),
                "verification_latency_ms": round(v_ms, 2),
                "live_gemini_used": llm_client.is_live_gemini,
            }
        )

        if npc_reaction is not None:
            session.turn_count = next_turn
            session.conversation_history.append(
                {
                    "turn": next_turn,
                    "npc_id": payload.npc_id,
                    "speaker": "Detective",
                    "role": "player",
                    "event": "present_clue",
                    "clue_id": resolved_fact_id,
                    "text": confrontation_prompt,
                    "game_time": world.current_game_time,
                }
            )
            session.conversation_history.append(
                {
                    "turn": next_turn,
                    "npc_id": payload.npc_id,
                    "speaker": npc_data["name"],
                    "role": "npc",
                    "text": npc_reaction.final_dialogue,
                    "game_time": world.current_game_time,
                    "verification_status": (
                        "safe_fallback"
                        if npc_reaction.used_safe_fallback
                        else npc_reaction.final_verification.overall_status
                    ),
                    "repair_attempts_used": npc_reaction.repair_attempts_used,
                    "used_safe_fallback": npc_reaction.used_safe_fallback,
                    "initial_violations": [
                        v.model_dump()
                        for v in npc_reaction.initial_verification.violations
                    ],
                    "original_draft_dialogue": npc_reaction.original_draft_dialogue,
                    "broken_cover_stories": broken_lies,
                    "unlocked_locations": unlocked_locs,
                    "newly_revealed_clues": revealed_clues,
                    "latency_ms": npc_reaction.total_latency_ms,
                    "verification_latency_ms": npc_reaction.verification_latency_ms,
                    "llm_provider": npc_reaction.llm_provider,
                }
            )
            succ_rep, fail_rep = summarize_repair_counts(
                initial_valid=npc_reaction.initial_verification.is_valid,
                repair_attempts_used=npc_reaction.repair_attempts_used,
                final_valid=npc_reaction.final_verification.is_valid,
                used_safe_fallback=npc_reaction.used_safe_fallback,
            )
            session.telemetry_log.append(
                {
                    "event_type": "interrogation",
                    "turn": next_turn,
                    "npc_id": payload.npc_id,
                    "question": confrontation_prompt,
                    "caught_rule_codes": [
                        v.rule_code
                        for v in npc_reaction.initial_verification.violations
                    ],
                    "successful_repairs": succ_rep,
                    "failed_repairs": fail_rep,
                    "used_safe_fallback": npc_reaction.used_safe_fallback,
                    "committed_actions_count": len(
                        npc_reaction.action_commit_report.applied_action_ids
                    ),
                    "total_latency_ms": npc_reaction.total_latency_ms,
                    "verification_latency_ms": npc_reaction.verification_latency_ms,
                    "live_gemini_used": npc_reaction.live_gemini_used,
                }
            )

        store.save_session(session)
        return PresentClueResponse(
            session_id=session.session_id,
            turn_number=session.turn_count,
            npc_id=payload.npc_id,
            clue_id=payload.clue_id,
            resolved_fact_id=resolved_fact_id,
            action_verification=verification,
            action_commit=commit_report,
            unlocked_locations=unlocked_locs,
            broken_cover_stories=broken_lies,
            newly_revealed_clues=revealed_clues,
            npc_reaction=npc_reaction,
            case_progress=_build_case_progress(world),
            clues=_build_clues_view(world),
            locations=_build_locations_view(world),
            suspects=_build_suspects_view(world),
            inventory=_build_inventory_view(world),
            dashboard=compute_dashboard_metrics(session.telemetry_log),
            graph=world.to_snapshot(),
        )
