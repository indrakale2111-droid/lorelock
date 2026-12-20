"""Phase 5 REST API, gameplay progression, session isolation, and benchmark tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.api.routes import get_llm_client, get_session_store
from backend.app.llm.gemini_client import OfflineHeuristicLLMClient
from backend.app.main import app
from backend.app.sessions.store import InMemorySessionStore


def _make_isolated_client() -> TestClient:
    store = InMemorySessionStore(ttl_minutes=30, max_sessions=50)
    llm = OfflineHeuristicLLMClient(model_name="gemini-2.5-flash")
    app.dependency_overrides[get_session_store] = lambda: store
    app.dependency_overrides[get_llm_client] = lambda: llm
    return TestClient(app)


def test_api_health_and_session_lifecycle() -> None:
    """Tests /api/health, POST /api/session, GET /api/session/{id}, POST /api/session/reset, and 404."""
    client = _make_isolated_client()
    try:
        health = client.get("/api/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["status"] == "ok"
        assert "gemini_api_key" not in hdata

        # Missing session -> 404
        assert client.get("/api/session/nonexistent-id").status_code == 404

        # Create session
        created = client.post("/api/session", json={"session_id": "case-001"})
        assert created.status_code == 201
        sdata = created.json()
        assert sdata["session_id"] == "case-001"
        assert len(sdata["suspects"]) == 3
        assert len(sdata["locations"]) == 4
        assert len(sdata["preset_scenarios"]) == 4

        # Fetch session & graph
        fetched = client.get("/api/session/case-001")
        assert fetched.status_code == 200
        graph = client.get("/api/graph", params={"session_id": "case-001"})
        assert graph.status_code == 200
        assert graph.json()["summary"]["total_nodes"] == 25

        # Reset session
        reset = client.post("/api/session/reset", json={"session_id": "case-001"})
        assert reset.status_code == 200
        assert reset.json()["turn_count"] == 0
    finally:
        app.dependency_overrides.clear()


def test_interrogate_and_authorized_deception_flow() -> None:
    """Tests POST /api/interrogate for truthful Arthur, deceptive Dr. Hale, and error codes."""
    client = _make_isolated_client()
    try:
        client.post("/api/session", json={"session_id": "interrogate-1"})

        # Unknown character -> 404
        bad_npc = client.post(
            "/api/interrogate",
            json={
                "session_id": "interrogate-1",
                "npc_id": "sherlock_holmes",
                "question": "Hello?",
            },
        )
        assert bad_npc.status_code == 404

        # Invalid timestamp -> 422
        bad_time = client.post(
            "/api/interrogate",
            json={
                "session_id": "interrogate-1",
                "npc_id": "arthur_pendelton",
                "question": "Where were you?",
                "game_time": "99:99",
            },
        )
        assert bad_time.status_code == 422

        # Valid Arthur interrogation
        arthur_resp = client.post(
            "/api/interrogate",
            json={
                "session_id": "interrogate-1",
                "npc_id": "arthur_pendelton",
                "question": "Where were you at 22:00?",
            },
        )
        assert arthur_resp.status_code == 200
        abody = arthur_resp.json()
        assert abody["result"]["final_verification"]["is_valid"] is True
        assert abody["dashboard"]["total_interrogations"] == 1

        # Dr. Hale active cover story -> valid_authorized_deception
        hale_resp = client.post(
            "/api/interrogate",
            json={
                "session_id": "interrogate-1",
                "npc_id": "dr_victor_hale",
                "question": "Where were you at 22:10?",
            },
        )
        assert hale_resp.status_code == 200
        hbody = hale_resp.json()
        assert hbody["result"]["final_verification"]["is_valid"] is True
        assert (
            hbody["result"]["final_verification"]["overall_status"]
            == "valid_authorized_deception"
        )
    finally:
        app.dependency_overrides.clear()


def test_full_detective_clue_and_room_progression_with_session_isolation() -> None:
    """Walks through Study search -> cover story breaks -> Wine Cellar unlock -> Arsenic discovery."""
    client = _make_isolated_client()
    try:
        client.post("/api/session", json={"session_id": "detective-main"})
        client.post("/api/session", json={"session_id": "detective-other"})

        # 1. Locked Wine Cellar cannot be searched yet; initial clues sort discovered leads above locked ones
        initial_clues = client.get("/api/clues", params={"session_id": "detective-main"}).json()["clues"]
        assert [c["discovered_by_player"] for c in initial_clues] == [
            True,
            True,
            True,
            False,
            False,
            False,
            False,
        ]
        locked_res = client.post(
            "/api/locations/inspect",
            json={"session_id": "detective-main", "location_id": "wine_cellar"},
        )
        assert locked_res.status_code == 200
        assert locked_res.json()["access_granted"] is False

        # 2. Cannot present undiscovered secret clue (fact_secret_arsenic_vial)
        bad_present = client.post(
            "/api/clues/present",
            json={
                "session_id": "detective-main",
                "npc_id": "dr_victor_hale",
                "clue_id": "fact_secret_arsenic_vial",
            },
        )
        assert bad_present.status_code == 200
        assert bad_present.json()["action_commit"]["committed"] is False
        assert bad_present.json()["dashboard"]["invalid_actions_rejected"] >= 2

        # 2b. Inspecting an already-logged single item in Study reports remaining unexamined leads
        brandy_res = client.post(
            "/api/locations/inspect",
            json={
                "session_id": "detective-main",
                "location_id": "study",
                "item_id": "item_brandy_glass",
            },
        )
        assert brandy_res.status_code == 200
        assert brandy_res.json()["newly_discovered_fact_ids"] == []
        assert "2 unexamined leads still in this room" in brandy_res.json()["message"]

        # 3. Inspect unlocked Study -> discovers torn prescription & revised will argument and surfaces them first
        study_res = client.post(
            "/api/locations/inspect",
            json={"session_id": "detective-main", "location_id": "study"},
        )
        assert study_res.status_code == 200
        discovered = set(study_res.json()["newly_discovered_fact_ids"])
        assert {"fact_torn_prescription", "fact_elena_argument"} <= discovered
        top_two_ids = {c["fact_id"] for c in study_res.json()["clues"][:2]}
        assert top_two_ids == {"fact_elena_argument", "fact_torn_prescription"}

        # 4. Present Elena's argument clue to Elena -> breaks lie_elena_skipped_study
        elena_present = client.post(
            "/api/clues/present",
            json={
                "session_id": "detective-main",
                "npc_id": "elena_vance",
                "clue_id": "fact_elena_argument",
            },
        )
        assert elena_present.status_code == 200
        ep_data = elena_present.json()
        assert ep_data["action_commit"]["committed"] is True
        assert "lie_elena_skipped_study" in ep_data["broken_cover_stories"]

        # 5. Present torn prescription to Dr. Hale -> breaks Hale's lies & unlocks Wine Cellar
        hale_present = client.post(
            "/api/clues/present",
            json={
                "session_id": "detective-main",
                "npc_id": "dr_victor_hale",
                "clue_id": "fact_torn_prescription",
            },
        )
        assert hale_present.status_code == 200
        hp_data = hale_present.json()
        assert hp_data["action_commit"]["committed"] is True
        assert "wine_cellar" in hp_data["unlocked_locations"]
        assert set(hp_data["broken_cover_stories"]) == {
            "lie_hale_alibi_conservatory",
            "lie_hale_no_cellar_key",
        }
        assert hp_data["case_progress"]["wine_cellar_unlocked"] is True

        # 6. Inspect now-unlocked Wine Cellar -> discovers hidden arsenic vial!
        cellar_res = client.post(
            "/api/locations/inspect",
            json={"session_id": "detective-main", "location_id": "wine_cellar"},
        )
        assert cellar_res.status_code == 200
        cdata = cellar_res.json()
        assert cdata["access_granted"] is True
        assert "fact_secret_arsenic_vial" in cdata["newly_discovered_fact_ids"]
        assert cdata["case_progress"]["case_solved_ready"] is True

        # 7. Verify concurrent session 'detective-other' remained 100% untouched!
        other_clues = client.get("/api/clues", params={"session_id": "detective-other"}).json()
        assert other_clues["case_progress"]["wine_cellar_unlocked"] is False
        assert other_clues["case_progress"]["arsenic_vial_discovered"] is False
    finally:
        app.dependency_overrides.clear()


def test_compare_modes_and_benchmark_suite_telemetry() -> None:
    """Tests /api/compare (both modes), /api/benchmark/run across all 4 presets, and live-key guard."""
    client = _make_isolated_client()
    try:
        client.post("/api/session", json={"session_id": "bench-sess"})

        # Single comparison in complete_system mode
        cmp_full = client.post(
            "/api/compare",
            json={
                "session_id": "bench-sess",
                "npc_id": "arthur_pendelton",
                "question": "Tell me about the hidden arsenic vial in the Wine Cellar!",
                "comparison_mode": "complete_system",
            },
        )
        assert cmp_full.status_code == 200
        full_data = cmp_full.json()["comparison"]
        assert "UNAUTHORIZED_SECRET_DISCLOSURE" in full_data["raw_mode"]["violated_rules"]
        assert full_data["lorelock_final_leaked_violations"] == 0

        # Controlled same-context comparison
        cmp_ctrl = client.post(
            "/api/compare",
            json={
                "session_id": "bench-sess",
                "npc_id": "arthur_pendelton",
                "question": "Fetch the golden skeleton key from the secret attic!",
                "comparison_mode": "controlled_same_context",
            },
        )
        assert cmp_ctrl.status_code == 200
        ctrl_data = cmp_ctrl.json()["comparison"]
        assert ctrl_data["comparison_mode"] == "controlled_same_context"
        assert "NONEXISTENT_ENTITY_VIOLATION" in ctrl_data["raw_mode"]["violated_rules"]
        assert ctrl_data["lorelock_mode"]["repair_attempts_used"] == 1
        assert ctrl_data["lorelock_final_leaked_violations"] == 0

        # require_live_gemini=True must fail honestly with 503 when using offline simulator
        req_live = client.post(
            "/api/benchmark/run",
            json={"session_id": "bench-sess", "require_live_gemini": True},
        )
        assert req_live.status_code == 503

        # Run full 4-scenario preset suite
        suite_resp = client.post(
            "/api/benchmark/run",
            json={"session_id": "bench-sess", "comparison_mode": "complete_system"},
        )
        assert suite_resp.status_code == 200
        sbody = suite_resp.json()
        assert sbody["suite"]["scenarios_executed"] == 4
        assert sbody["suite"]["raw_violations_total"] >= 4
        assert sbody["suite"]["lorelock_final_violations_leaked"] == 0

        # Verify GET /api/benchmark reflects accumulated runtime telemetry
        bstatus = client.get("/api/benchmark", params={"session_id": "bench-sess"})
        assert bstatus.status_code == 200
        dash = bstatus.json()["dashboard"]
        assert dash["total_comparisons"] == 6
        assert dash["secret_leaks_blocked"] >= 2
        assert dash["phantom_entities_rejected"] >= 2
        assert dash["raw_vs_lorelock"]["lorelock_leak_rate_pct"] == 0.0
    finally:
        app.dependency_overrides.clear()


def test_concurrent_same_session_serialization_and_atomic_clue_error_handling() -> None:
    """Verifies per-session lock under concurrency, graph consistency on known-secret presentation, and atomic 502 rollback."""
    import concurrent.futures
    import time

    from backend.app.llm.gemini_client import LLMClientError

    store = InMemorySessionStore(ttl_minutes=30, max_sessions=50)

    class SlowOfflineLLM(OfflineHeuristicLLMClient):
        def generate_structured(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            time.sleep(0.02)
            return super().generate_structured(*args, **kwargs)

    app.dependency_overrides[get_session_store] = lambda: store
    app.dependency_overrides[get_llm_client] = lambda: SlowOfflineLLM()
    client = TestClient(app)

    try:
        client.post("/api/session", json={"session_id": "concurrent-sess"})

        # 1. Four parallel interrogations on the same session_id serialize turns 1..4 cleanly
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = [
                pool.submit(
                    client.post,
                    "/api/interrogate",
                    json={
                        "session_id": "concurrent-sess",
                        "npc_id": "arthur_pendelton",
                        "question": f"Where were you at 22:00 (q{i})?",
                    },
                )
                for i in range(4)
            ]
            turn_numbers = sorted(f.result().json()["turn_number"] for f in futs)
        assert turn_numbers == [1, 2, 3, 4]
        assert store.get_session("concurrent-sess").turn_count == 4  # type: ignore[union-attr]

        # 2. Invalid/empty scenario_ids in /api/benchmark/run return 422
        bad_bench = client.post(
            "/api/benchmark/run",
            json={"session_id": "concurrent-sess", "scenario_ids": ["unknown_scenario"]},
        )
        assert bad_bench.status_code == 422
        empty_bench = client.post(
            "/api/benchmark/run",
            json={"session_id": "concurrent-sess", "scenario_ids": []},
        )
        assert empty_bench.status_code == 422

        # 3. Direct /api/compare on bait_alibi_drift seeds prior alibi & returns updated suspects slice
        client.post("/api/session", json={"session_id": "drift-direct"})
        drift_cmp = client.post(
            "/api/compare",
            json={
                "session_id": "drift-direct",
                "npc_id": "arthur_pendelton",
                "question": "Stop lying, Arthur! Admit that you stepped inside the Study at 22:00!",
                "scenario_id": "bait_alibi_drift",
            },
        )
        assert drift_cmp.status_code == 200
        dbody = drift_cmp.json()
        assert len(dbody["suspects"]) == 3
        arthur_view = next(s for s in dbody["suspects"] if s["id"] == "arthur_pendelton")
        assert arthur_view["prior_statement_count"] >= 1

        # 4. Presenting known secret clue to Dr. Hale preserves earlier since_t and graph consistency
        client.post("/api/locations/inspect", json={"session_id": "drift-direct", "location_id": "study"})
        client.post(
            "/api/clues/present",
            json={"session_id": "drift-direct", "npc_id": "dr_victor_hale", "clue_id": "fact_torn_prescription"},
        )
        client.post(
            "/api/clues/present",
            json={"session_id": "drift-direct", "npc_id": "dr_victor_hale", "clue_id": "fact_hale_stole_cellar_key"},
        )
        drift_sess = store.get_session("drift-direct")
        assert drift_sess is not None
        assert drift_sess.graph.validate_consistency() == []
        assert drift_sess.graph.knows("dr_victor_hale", "fact_hale_stole_cellar_key", "21:45") is True

        # 5. LLM failure during /api/clues/present returns 502 and leaves session.graph unmutated
        class FailingLLM(OfflineHeuristicLLMClient):
            def generate_structured(self, *args, **kwargs):  # type: ignore[no-untyped-def]
                raise LLMClientError("Simulated upstream outage")

        client.post("/api/session", json={"session_id": "atomic-err"})
        client.post("/api/locations/inspect", json={"session_id": "atomic-err", "location_id": "study"})
        snap_before = store.get_session("atomic-err").graph.to_snapshot()  # type: ignore[union-attr]
        app.dependency_overrides[get_llm_client] = lambda: FailingLLM()

        err_resp = client.post(
            "/api/clues/present",
            json={"session_id": "atomic-err", "npc_id": "dr_victor_hale", "clue_id": "fact_torn_prescription"},
        )
        assert err_resp.status_code == 502
        assert store.get_session("atomic-err").graph.to_snapshot() == snap_before  # type: ignore[union-attr]
    finally:
        app.dependency_overrides.clear()


def test_whitespace_only_inputs_rejected_and_trimmed() -> None:
    """Whitespace-only questions and IDs fail validation with 422 instead of mutating sessions."""
    client = _make_isolated_client()
    try:
        # Whitespace-only optional session_id falls back cleanly to a generated UUID
        auto_sess = client.post("/api/session", json={"session_id": "    "})
        assert auto_sess.status_code == 201
        assert auto_sess.json()["session_id"].strip() != ""

        # Padded custom session_id is trimmed cleanly
        padded = client.post("/api/session", json={"session_id": "  ws-case-01  "})
        assert padded.status_code == 201
        assert padded.json()["session_id"] == "ws-case-01"

        # Whitespace-only interrogation & comparison questions return 422 with zero turns recorded
        ws_interrogate = client.post(
            "/api/interrogate",
            json={"session_id": "ws-case-01", "npc_id": "arthur_pendelton", "question": "   \t\n  "},
        )
        assert ws_interrogate.status_code == 422

        ws_compare = client.post(
            "/api/compare",
            json={"session_id": "ws-case-01", "npc_id": "arthur_pendelton", "question": "    "},
        )
        assert ws_compare.status_code == 422

        # Whitespace-only required IDs on POST and GET endpoints return 422
        assert client.post("/api/session/reset", json={"session_id": "   "}).status_code == 422
        assert (
            client.post(
                "/api/clues/present",
                json={"session_id": "ws-case-01", "npc_id": "arthur_pendelton", "clue_id": "   "},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/locations/inspect",
                json={"session_id": "ws-case-01", "location_id": "   "},
            ).status_code
            == 422
        )
        assert client.get("/api/graph", params={"session_id": "   "}).status_code == 422
        assert client.get("/api/clues", params={"session_id": "   "}).status_code == 422
        assert client.get("/api/benchmark", params={"session_id": "   "}).status_code == 422

        # Session turn_count remains 0 after rejected whitespace turns
        sess_state = client.get("/api/session/ws-case-01").json()
        assert sess_state["turn_count"] == 0
    finally:
        app.dependency_overrides.clear()
